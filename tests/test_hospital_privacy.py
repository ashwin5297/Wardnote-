"""Regression cases for structured identity fields, revisions and HL7 messaging."""
import json
from pathlib import Path
import re
from types import SimpleNamespace

import pytest

import batch_scrub
from src import ai, hims, hl7, release
from src.json_input import read_json
from src.scrubber import InputProblem, Scrubber
from src.surrogates import person_alias
from src.ui import extract, revised_record

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
MESSAGE = (EXAMPLES / "synthetic.hl7").read_text(encoding="utf-8")


def synthetic_bundle():
    bundle = json.loads((EXAMPLES / "synthetic-document.json").read_bytes())
    composition, patient = [entry["resource"] for entry in bundle["entry"]]
    patient.update({
        "identifier": [{"value": "CHART-777", "type": {"coding": [{"code": "MR"}]}},
                       {"value": "ALT-42"}, {"value": "NEVER-IN-NOTE"}],
        "name": [{"use": "official", "given": ["Noma"], "family": "Testlong"},
                 {"text": "Nomi Example"}],
        "address": [{"line": ["31 Imaginary Lane"], "city": "Fictiontown"}],
        "telecom": [{"system": "phone", "value": "205550121"}],
    })
    composition["subject"]["display"] = "N. Testlong"
    composition["section"][0]["text"]["div"] = (
        "<div>Noma Testlong (N. Testlong), known as Nomi Example, from Fictiontown returned for follow-up."
        "<br/>Nomi was advised to continue oral fluids. Reference ALT-42. Contact 20 555 0121. "
        "Additional telephone +44 20 7946 0000. Stable at routine reassessment on March 15, 2025.</div>"
    )
    return bundle


@pytest.mark.parametrize("force_collision", [False, True])
def test_secondary_identifiers_removed_through_undo_export_and_ai(tmp_path, monkeypatch, force_collision):
    data = json.dumps(synthetic_bundle()).encode()
    row, = extract(data, ".json", Scrubber(), "eng")
    assert row["candidate"] and "oral fluids" in row["clean"]
    secrets = ["Noma", "Testlong", "Nomi", "Example", "Fictiontown", "ALT-42", "555", "7946", "2025"]
    assert all(token not in row["clean"] for token in secrets)
    assert "NEVER-IN-NOTE" not in json.dumps(row)
    assert "31 Imaginary Lane" not in json.dumps(row)
    source = "".join(before + value for before, value, kind in row["parts"]) + row["tail"]
    payload = {"text": source, "patient_id": "CHART-777", "patient_name": "Noma Testlong",
               "source_terms": json.loads(json.dumps(row["source_terms"])), "manual_terms": ["routine"]}
    revised = revised_record(payload, Scrubber())
    assert revised["clean"] == row["clean"].replace("routine", "<PRIVATE>")
    undone = revised_record({**payload, "manual_terms": []}, Scrubber())
    assert undone["clean"] == row["clean"]
    gate = ai.check(revised["clean"] + " Nomi lives in Fictiontown.", revised["source_terms"], Scrubber(), b"key")
    assert "ticket" not in gate and "Nomi" not in gate["suggested"] and "Fictiontown" not in gate["suggested"]
    file = tmp_path / "source.json"
    file.write_bytes(data)
    output = tmp_path / "review"
    # A short string like "555" can also occur by chance in random hex metadata.
    # Force this case in one run without changing the real salt generator.
    if force_collision:
        monkeypatch.setattr(batch_scrub, "secrets", SimpleNamespace(token_hex=lambda n: "55" * n))
    batch_scrub.main([str(file), str(output)])
    assert json.loads((output / "candidates.jsonl").read_bytes()) == row["candidate"]
    for artifact in output.iterdir():
        contents = artifact.read_text(encoding="utf-8")
        if artifact.name == "deid_audit_report.json":
            audit = read_json(contents)
            entry, = audit["verified_rows"]
            salt = entry.pop("salt")
            assert re.fullmatch("[0-9a-f]{32}", salt)
            if force_collision:
                assert salt == "55" * 16
            original, = batch_scrub.records(file, "eng")
            assert entry.pop("source_digest") == release.source_digest(original, salt)
            assert entry.pop("fingerprint") == release.fingerprint(row["candidate"]["text"], entry["ranges"])
            # Search every remaining field, including any unexpected additions.
            contents = json.dumps(audit, ensure_ascii=False)
        assert all(token not in contents for token in secrets)


def test_section_with_narrative_cannot_hide_mismatched_reference():
    bundle = synthetic_bundle()
    bundle["entry"][0]["resource"]["section"][0]["entry"] = [{"reference": "Observation/wrong"}]
    bundle["entry"].append({"resource": {"resourceType": "Observation", "id": "wrong",
                                         "subject": {"reference": "Patient/other"}}})
    with pytest.raises(InputProblem, match="different patient"):
        hims.fhir_row(bundle)


def test_plain_table_cannot_supply_importer_metadata(tmp_path):
    file = tmp_path / "in.jsonl"
    file.write_text(json.dumps({"text": "Patient recovered.", "source_terms": [["PRIVATE", "recovered"]]}))
    assert list(batch_scrub.records(file, "eng")) == [{"text": "Patient recovered."}]


def test_hl7_messages_have_independent_identities_and_keep_clinical_text(tmp_path):
    second = MESSAGE.replace("ORU^R01", "MDM^T02").replace("CHART-777", "CHART-778")
    second = second.replace("oral fluids.", r"rest \T\ oral fluids.~Continue treatment.")
    second += "NTE|1||Record ALT-42 checked.\n"
    combined = (MESSAGE + second).replace("\n", "\r").encode()
    rows = extract(combined, ".hl7", Scrubber(), "eng")
    assert len(rows) == 2
    assert "rest & oral fluids.\nContinue treatment." in rows[1]["clean"]
    assert "Follow-up\n" in rows[0]["clean"] and "\nRepeat the examination" in rows[0]["clean"]
    assert "Record <UHID> checked." in rows[1]["clean"]
    assert all("Noma" not in row["clean"] and "MSH|" not in row["clean"] for row in rows)
    key = tmp_path / "key"
    key.write_bytes(bytes(range(32)))
    source = tmp_path / "values.hl7"
    source.write_bytes(combined)
    output = tmp_path / "batch"
    batch_scrub.main([str(source), str(output), "--surrogates", "--key-file", str(key)])
    lines = (output / "candidates.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2
    for line, chart in zip(lines, ["CHART-777", "CHART-778"]):
        alias = person_alias(key.read_bytes(), "Noma Invented", chart)
        assert json.loads(line)["text"].count(alias) == 2
        assert all(s not in line for s in ("Noma", "ALT-42", "CHART-", "MSH|", "TEST01"))


@pytest.mark.parametrize("bad_message", [
    MESSAGE.replace("ORU^R01", "ADT^A01"),
    MESSAGE.replace("OBX|1|TX", "OBX|1|ED"),
    MESSAGE.replace("||||||F", "||||||D"),
    MESSAGE.replace("planned", "\\Z99\\"),
    MESSAGE.replace("OBR|", "PID|2||OTHER-999\nOBR|"),
    MESSAGE.replace("PID|", "XXX|"),
    "MSH|^~\\&|partial",
])
def test_hl7_rejects_unsupported_data_without_leaking_or_leaving_partial_batch(tmp_path, bad_message):
    with pytest.raises(InputProblem) as error:
        list(hl7.rows(bad_message.encode()))
    assert "CHART-777" not in str(error.value)
    source = tmp_path / "reports.hl7"
    source.write_text(MESSAGE + bad_message, encoding="utf-8")
    with pytest.raises(SystemExit):
        batch_scrub.main([str(source), str(tmp_path / "review")])
    assert not (tmp_path / "review").exists()


def test_unspaced_names_and_repeated_components_without_an_id():
    bundle = synthetic_bundle()
    composition, patient = [entry["resource"] for entry in bundle["entry"]]
    patient["name"] = [{"family": "王", "given": ["小明"]}]
    composition["section"][0]["text"]["div"] = "<div>患者王小明复诊，现已好转。</div>"
    record, = extract(json.dumps(bundle).encode(), ".json", Scrubber(), "eng")
    assert record["clean"] == "患者<PERSON>复诊，现已好转。"
    key = bytes(range(32))
    scrubber = Scrubber(key=key, surrogate=True)
    text, matches = scrubber.scrub("Name: Noma Testlong\nNoma returned for review.")
    assert text.count(person_alias(key, "Noma Testlong")) == 2
    assert matches[1].score == .6
    clean, _ = Scrubber().scrub("मरीज का नाम: कल्पित व्यक्ति\nकल्पित आज लौटे।")
    assert clean.endswith("<PERSON> आज लौटे।")


def test_month_first_dates_preserve_intervals():
    from datetime import datetime
    scrubber = Scrubber(key=bytes(range(32)), shift=True)
    clean, _ = scrubber.scrub("March 15th, 2025\nMar 18 2025\n2025-03-20", "DEMO-ID")
    first, next_date, last = clean.splitlines()
    assert first != "March 15, 2025"
    dates = [datetime.strptime(v, fmt) for v, fmt in zip(
        (first, next_date, last), ("%B %d, %Y", "%b %d %Y", "%Y-%m-%d"))]
    assert (dates[1] - dates[0]).days == 3 and (dates[2] - dates[0]).days == 5
