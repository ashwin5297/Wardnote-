"""Synthetic forms, copy/paste encoding, and hospital record integrity."""
import json
from pathlib import Path
import unicodedata

import pytest

import app
import batch_scrub
from src import ai, evidence, hims
from src.scrubber import Scrubber, InputProblem
from src.ui import inspect_record, revised_record

NOTE = "The patient continued metformin 500 mg for diabetes. No rash was reported."
EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "synthetic-document.json"


@pytest.mark.parametrize("label,value", [
    ("Patient Name:", "synthetic person"), ("नाम:", "कल्पित व्यक्ति"),
    ("रोगी का नाम:", "परीक्षण मरीज"), ("DOB:", "19900420"),
    ("Patient ID:", "SYN-640"), ("MR No.:", "DEMO-842"), ("Hospital No.:", "DEMO-842"),
    ("UHID：", "SYN-932"), ("Mother's name:", "test relative"),
    ("Address:", "fictional place"), ("Phone:", "011 1234 5678"),
])
def test_wrapped_field_does_not_leave_personal_value(label, value):
    source = label + "\n  " + value + "\n" + NOTE
    row = inspect_record({"text": source}, Scrubber())
    assert value not in row["clean"] and row["candidate"]
    assert NOTE in row["clean"]
    assert source == "".join(a+b for a,b,_ in row["parts"]) + row["tail"]
    check = ai.check(row["clean"], [], Scrubber(), b"demo")
    assert "preview" in check and value not in check["preview"]


@pytest.mark.parametrize("term", [
    "Drug name: metformin", "Test Name: glucose", "Medication name: amoxicillin 250 mg",
    "Generic Name: paracetamol", "Disease name: diabetes mellitus",
    "Brand Name: clinical placeholder", "Lab Test Name: platelet count",
])
def test_clinical_name_fields_never_supply_patient_identity(term):
    raw = "Patient Name: demo person | " + term + "\n" + NOTE
    row = inspect_record({"text": raw}, Scrubber())
    assert "demo person" not in row["clean"] and term in row["clean"]
    assert row["candidate"] and NOTE in row["clean"]
    alias = Scrubber(key=bytes(range(32)), surrogate=True).scrub(raw)[0]
    assert term in alias and NOTE in alias


@pytest.mark.parametrize("label", ["Name", "Patient Name", "DOB", "MRN", "Address"])
def test_empty_label_does_not_consume_next_field(label):
    source = f"{label}:\nMedication: metformin 500 mg\n" + NOTE
    row = inspect_record({"text": source}, Scrubber())
    assert row["clean"] == source and row["candidate"]


def test_patient_status_is_a_reviewable_clinical_statement():
    status = "stable after treatment with metformin 500 mg"
    row = {"text": f"Patient: {status}\n" + NOTE, "manual_terms": []}
    review = revised_record(row, Scrubber())
    assert review["blocked"] and review["candidate"] is None
    q, = review["questions"]
    kept = revised_record({**row, "decisions": {q["id"]: "clinical"}}, Scrubber())
    assert kept["candidate"] and kept["clean"] == row["text"]


@pytest.mark.parametrize("form", ["NFC", "NFD"])
def test_equivalent_unicode_names_are_masked_without_rewriting_clinical_units(form):
    name = unicodedata.normalize(form, "José")
    other = unicodedata.normalize("NFD" if form == "NFC" else "NFC", "José")
    text = f"Name: {name} Invented\n{other} attended. Count 10⁶/µL. " + NOTE
    row = inspect_record({"text": text}, Scrubber())
    assert "Jos" not in row["clean"] and "10⁶/µL" in row["clean"] and row["candidate"]
    assert text == "".join(a+b for a,b,_ in row["parts"]) + row["tail"]
    check = ai.check(other+" attended. Count 10⁶/µL.", [["PERSON", name]], Scrubber(), b"demo")
    assert "preview" not in check and check["suggested"] == "<PRIVATE> attended. Count 10⁶/µL."
    clinical = hims.clinical_row(text, "", "", [("PERSON", name)])
    assert ("PERSON", other) in clinical["source_terms"]


@pytest.mark.parametrize("kind", ["UHID", "MRN", "Patient ID", "MR No."])
def test_two_different_charts_in_one_record_refused_in_default_mode(kind):
    source = f"{kind}: DEMO-001\n{NOTE}\n{kind}: DEMO-002\n{NOTE}"
    with pytest.raises(InputProblem) as exc:
        inspect_record({"text": source}, Scrubber())
    assert "DEMO" not in str(exc.value)
    same = source.replace("DEMO-002", "DEMO-001")
    assert "DEMO-001" not in inspect_record({"text": same}, Scrubber())["clean"]


@pytest.mark.parametrize("bad", [
    {"resourceType": "Observation", "id": "x", "status": "cancelled", "subject": {"reference": "Patient/demo-patient"}},
    {"resourceType": "Condition", "id": "x", "subject": {"reference": "Patient/other"}},
    None,
])
def test_narrative_cannot_hide_unsafe_bundle_reference(bad):
    bundle = json.loads(EXAMPLE.read_bytes())
    section = bundle["entry"][0]["resource"]["section"][0]
    section["entry"] = [{"reference": (bad["resourceType"] if bad else "Observation") + "/x"}]
    if bad:
        bundle["entry"].append({"resource": bad})
    with pytest.raises(InputProblem):
        hims.fhir_row(bundle)


@pytest.mark.parametrize("data", [{"valueQuantity": {"value": 9, "unit": "g/dL"}},
                                  {"component": [{"valueString": "Abnormal"}]}])
def test_numeric_observation_must_not_silently_become_a_comment_only(data):
    with pytest.raises(InputProblem):
        hims.fhir_row({"resourceType":"Observation", "status":"final", "note":[{"text": NOTE}], **data})


def test_duplicate_keys_never_silently_discard_a_field_or_change_evidence(tmp_path):
    source = tmp_path / "in.jsonl"
    source.write_text('{"text":"First","text":"'+NOTE+'"}\n')
    with pytest.raises(SystemExit):
        batch_scrub.main([str(source), str(tmp_path / "batch")])
    assert not (tmp_path / "batch").exists()
    with pytest.raises(InputProblem):
        hims.fhir_json(b'{"resourceType":"Observation","subject":{"reference":"Patient/a","reference":"Patient/b"}}')
    facts = json.dumps(evidence.suggest(NOTE, "pharma"))
    with pytest.raises(InputProblem):
        ai.validate_result('{"outcomes":["fabricated"],'+facts[1:], NOTE, "pharma")


def test_wrapped_fields_absent_from_all_terminal_outputs(tmp_path, monkeypatch):
    source = tmp_path / "scan.txt"
    source.write_text("MR No.:\nSYN-000437\nName:\nvery private\nDOB:\n19900420\nDrug name: metformin\n"+NOTE)
    out = tmp_path / "records"
    batch_scrub.main([str(source), str(out)])
    monkeypatch.setattr("builtins.input", lambda q: "y" if "Keep" in q else "COMPARED" if "COMPARED" in q else "APPROVE")
    for task,ext in (("notes","jsonl"),("pharma","csv"),("medications","jsonl")):
        target = tmp_path / (task+"."+ext)
        app.review(out, target, task, source=source)
        assert "metformin" in target.read_text()
    for file in [*out.iterdir(), *tmp_path.glob("*.jsonl"), tmp_path/"pharma.csv"]:
        assert all(token not in file.read_text() for token in ["SYN-000437", "very private", "19900420"])


@pytest.mark.parametrize("value", ["demo@example.invalid", "9999900001", "PAT-000234"])
def test_clinical_confirmation_never_suppresses_a_nearby_identifier(value):
    data = {"text": "Patient: stable but please contact " + value + "\n" + NOTE,
            "patient_id": "PAT-000234", "manual_terms": []}
    row = revised_record(data, Scrubber())
    assert row["blocked"]
    choices = {q["id"]: "clinical" for q in row["questions"]}
    fixed = revised_record({**data, "decisions": choices}, Scrubber())
    assert fixed["candidate"] and "stable" in fixed["clean"] and value not in fixed["clean"]
    assert all(value not in q["value"] for q in fixed["questions"])


@pytest.mark.parametrize("label,value", [
    ("Medical Record Number", "SYN-483"), ("Parent", "relative example"),
    ("Emergency contact", "fictional adult"), ("Patient name", "Smt. demo relative"),
    ("Name", "Shri. synthetic adult"), ("Contact", "+91 99999 00001 ext 277"),
])
def test_additional_hospital_fields(label, value):
    text = f"{label}: {value}\n" + NOTE
    inspected = inspect_record({"text":text}, Scrubber())
    assert inspected["candidate"] and value.split()[-1] not in inspected["clean"]
    assert NOTE in inspected["clean"]


def test_birth_date_label_ends_at_prescription_field():
    row = inspect_record({"text":"Date of birth: 24/11/1990, Rx: metformin 500 mg\n"+NOTE}, Scrubber())
    assert "1990" not in row["clean"] and "Rx: metformin 500 mg" in row["clean"]


def contained_observation():
    patient = {"resourceType": "Patient", "id": "indemo",
               "identifier": [{"system": "urn:mr", "value": "CHART-66",
                               "type": {"coding": [{"code": "MR"}]}}],
               "name": [{"given": ["sample"], "family": "demo"}],
               "birthDate": "1990-01-02", "address": [{"city":"privatevillage"}]}
    return {"resourceType": "Observation", "status": "final", "contained": [patient],
            "subject": {"reference":"#indemo"},
            "valueString": "sample demo from privatevillage returned. CHART-66, 19900102. " + NOTE}


def test_embedded_fhir_patient_identity_is_used_for_privacy_and_revisions():
    source = hims.fhir_row(contained_observation())
    assert source["patient_id"] == "CHART-66"
    row = revised_record({**source, "source_terms": json.loads(json.dumps(source["source_terms"])),
                          "manual_terms": ["returned"]}, Scrubber())
    assert row["candidate"] and NOTE in row["clean"]
    assert all(x not in row["clean"] for x in ("sample", "demo", "privatevillage", "CHART", "19900102"))


@pytest.mark.parametrize("case", ["missing", "other", "conflicting", "duplicated", "nonpatient"])
def test_embedded_fhir_patient_must_resolve_uniquely(case):
    data = contained_observation()
    if case == "missing":
        del data["contained"]
    elif case == "other":
        data["subject"]["reference"] = "#wrong"
    elif case == "conflicting":
        data["subject"]["identifier"] = {"system": "urn:mr", "value": "CHART-77"}
    elif case == "duplicated":
        data["contained"].append(dict(data["contained"][0]))
    else:
        data["contained"][0]["resourceType"] = "Practitioner"
    with pytest.raises(InputProblem):
        hims.fhir_row(data)


@pytest.mark.parametrize("label", ["Admission Number", "Lab No.", "Visit ID", "Accession Number"])
def test_visit_and_report_identifiers_are_secondary_masks(label):
    raw = f"UHID: SYN-12\n{label}: VIS-850\nRefer to VIS-850. " + NOTE
    row = inspect_record({"text": raw}, Scrubber())
    assert row["candidate"] and "VIS-850" not in row["clean"]
    out, _ = Scrubber(key=bytes(range(32)), surrogate=True).scrub(raw)
    assert "VIS-850" not in out and "SYN-12" not in out


def test_complete_medication_fields_exclude_unrelated_follow_up():
    raw = "Generic Name: syntheticmed\nDose: 20 mg\nFollow up in three weeks."
    facts = evidence.suggest(raw, "pharma")
    assert "Generic Name: syntheticmed" in facts["medications"]
    assert facts["regimens"] == ["Dose: 20 mg"]
    assert "Follow up" not in str(facts)
    facts = evidence.suggest("Metformin 500 mg. No adverse reactions were reported.", "pharma")
    assert facts["reported_events"] == ["No adverse reactions were reported."]


@pytest.mark.parametrize("label,value,following", [
    ("Patient name:", "very private", ", Age: 30"),
    ("Name:", "very private", "\tDose: 500 mg"),
    ("Patient name:", "very private", " DOB: 1987-10-12"),
    ("MRN:", "SYN-531", ", Age: 45"),
    ("MR No.:", "SYN-531", ", Rx: metformin"),
    ("Name:", "very private", ""),
    ("Date of Birth:", "20000109", ""),
])
@pytest.mark.parametrize("gap", ["\n", "\n \n"])
def test_wrapped_columns_separate_fields(label, value, following, gap):
    raw = label + gap + value + following + "\n" + NOTE
    row = inspect_record({"text": raw}, Scrubber())
    assert value not in row["clean"] and row["candidate"]
    if "DOB:" in following:
        assert "1987" not in row["clean"]
    else:
        assert following in row["clean"]
    assert NOTE in row["clean"]


@pytest.mark.parametrize("label,value", [
    ("NHS Number:", "123 456 7890"), ("NHI:", "SYN0001"), ("CPF:", "111.222.333-00"),
    ("Emirates ID:", "000-0000-0000000-0"), ("National ID:", "SYN-ABC-120"),
    ("رقم الهوية:", "0000000012"), ("身份证号：", "SYN0000123"), ("Medicare ID#", "1234-TEST"),
])
def test_wrapped_international_id_and_repetition(label, value):
    source = f"{label}\r\n  \r\n  {value} Dose: 25 mg\nRef {value}.\n{NOTE}"
    row = inspect_record({"text": source}, Scrubber())
    assert value not in row["clean"] and row["candidate"]
    assert "Dose: 25 mg" in row["clean"] and NOTE in row["clean"]
    preview = ai.check(row["clean"], [], Scrubber(), b"demo")["preview"]
    assert value not in preview


@pytest.mark.parametrize("label", ["National ID", "NHI", "Lab No.", "MR No.", "Patient ID"])
def test_other_id_column_does_not_expose_wrapped_name(label):
    source = f"Patient name:\nprivate person {label}: SYN0000123, Dose: 500 mg\n{NOTE}"
    clean = Scrubber().scrub(source)[0]
    assert "private person" not in clean and "SYN0000123" not in clean
    assert "Dose: 500 mg" in clean and NOTE in clean


@pytest.mark.parametrize("field,value", [
    ("Aadhaar", "0000 0000 0000"), ("ABHA", "00-1111-2222-3333"), ("PAN", "ABCDE0000F"),
    ("Emergency Contact", "fictional relative"), ("Phone No.", "000 000 0000"),
    ("पता", "निजी पता"), ("Mother's Name", "fictional relative"),
])
def test_wrapped_name_before_other_private_columns(field, value):
    raw = f"Patient name:\n\n\n\nprivate person {field}: {value} Dose: 500 mg\n{NOTE}"
    clean = Scrubber().scrub(raw)[0]
    assert "private person" not in clean and value not in clean
    assert "Dose: 500 mg" in clean and NOTE in clean


def test_unrecognized_wrapped_column_requires_reformatting():
    with pytest.raises(InputProblem, match="column"):
        Scrubber().scrub("Patient Name:\nprivate person Local category: unspecified\n" + NOTE)


def test_repeated_national_identifier_does_not_silently_destroy_a_dose():
    source = {"text": "National ID: 500\nDose: 500 mg\n" + NOTE, "manual_terms": []}
    review = revised_record(source, Scrubber())
    assert review["blocked"] and review["candidate"] is None
    assert len(review["questions"]) == 2
    choices = {q["id"]: "clinical" for q in review["questions"]}
    result = revised_record({**source, "decisions": choices}, Scrubber())
    assert result["candidate"] and result["clean"] == "National ID: <PRIVATE>\nDose: 500 mg\n" + NOTE


def test_old_review_format_is_rejected_even_with_candidate_fingerprints(tmp_path):
    source = tmp_path / "example.txt"
    source.write_text(NOTE)
    batch = tmp_path / "batch"
    batch_scrub.main([str(source), str(batch)])
    audit = batch / "deid_audit_report.json"
    info = json.loads(audit.read_bytes())
    info["review_version"] = 2
    audit.write_text(json.dumps(info))
    with pytest.raises(InputProblem, match="Import the original"):
        app.review(batch, tmp_path / "out.jsonl")


def test_pdf_with_wrapped_identifiers_keeps_medication(tmp_path):
    import pymupdf
    original = tmp_path / "test.pdf"
    with pymupdf.open() as doc:
        page = doc.new_page()
        for i, text in enumerate(["Name:", "synthetic relative", "MRN:", "SYN-4321",
                                  "Drug name: metformin", NOTE]):
            page.insert_text((40, 60 + i*24), text)
        hidden = [page.search_for(value)[0] for value in ["synthetic relative", "SYN-4321"]]
        keep = page.search_for("metformin")[0]
        doc.save(original)
    dest = tmp_path / "batch"
    batch_scrub.main([str(original), str(dest), "--redact-pdf"])
    clean = (dest/"review-000001.txt").read_text()
    assert "synthetic" not in clean and "SYN-" not in clean and "Drug name: metformin" in clean
    with pymupdf.open(dest / "unreviewed-pdfs/UNREVIEWED-000001.pdf") as pdf:
        for rect in hidden:
            assert max(pdf[0].get_pixmap(clip=rect + (2, 2, -2, -2)).samples) < 20
        pix = pdf[0].get_pixmap(clip=keep).samples
        assert min(pix) < 100 and max(pix) == 255
