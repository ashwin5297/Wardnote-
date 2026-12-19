"""End-to-end privacy and clinical integrity checks. All examples are invented."""
import json
from pathlib import Path

import pytest

import app
import batch_scrub
from src import ai, evidence, final_review, hims
from src.export_medgemma import reviewed_output
from src.scrubber import InputProblem, Scrubber
from src.ui import inspect_record, revised_record

TAIL = "The patient received metformin 500 mg orally for diabetes. Follow up in 22 days."
BASE = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("line,secret", [
    ("Patient Name: Invented, Jamie", "Jamie"),
    ("UHID: SYN-01 | Patient name: Noma Invented", "Noma"),
    ("Name: demo | Guardian: remi fiction", "remi"),
    ("DOB: 24-Mar-1989", "1989"), ("Birth date: 2004/01/24", "2004"),
    ("MRN: SYN-01 | Date of birth: 15th April 2003", "2003"),
    ("नाम: काल्पनिक शर्मा", "शर्मा"), ("डॉक्टर: डेमो व्यक्ति", "व्यक्ति"),
    ("Ward: imaginaryward", "imaginaryward"), ("Village: imaginaryvillage", "imaginaryvillage"),
    ("Consultant: syntheticprovider", "syntheticprovider"),
    ("Address: Fictionville | Diagnosis: asthma | Medication: salbutamol 100 mcg", "Fictionville"),
])
def test_complete_form_values(line, secret):
    row = inspect_record({"text": line + "\n" + TAIL}, Scrubber())
    assert row["candidate"] and secret not in str(row["candidate"])
    assert TAIL in row["clean"]
    if "Diagnosis:" in line:
        assert "asthma | Medication: salbutamol 100 mcg" in row["clean"]
    check = ai.check(row["clean"], row["privacy_hints"], Scrubber(), b"key")
    assert "preview" in check and secret not in check["preview"]


def test_preserve_clinical_symbols_while_checking_hidden_identifiers():
    text = "Cell count 4.5 × 10⁶/µL. Review in ½ hour. Follow up as directed."
    assert ai.check(text, [], Scrubber(), b"key")["note"] == text
    hidden = "Contact sample\u200b@example.invalid\n" + text
    assert "preview" not in ai.check(hidden, [], Scrubber(), b"key")
    assert not inspect_record({"text": hidden}, Scrubber())["candidate"]


@pytest.mark.parametrize("bad", [{}, {"identifier": {"system": "urn:demo", "value": "other"}},
                                {"reference": "Patient/demo-patient", "identifier": {"system": "urn:demo", "value": "other"}}])
def test_bundle_must_prove_subject(bad):
    bundle = json.loads((BASE / "examples/synthetic-document.json").read_bytes())
    comp, patient = [entry["resource"] for entry in bundle["entry"]]
    patient["identifier"] = [{"system": "urn:demo", "value": "right"}]
    comp["section"] = [{"entry": [{"reference": "Observation/x"}]}]
    item = {"resourceType": "Observation", "id": "x", "status": "final", "valueString": TAIL}
    bundle["entry"].append({"resource": item})
    item["subject"] = {"identifier": patient["identifier"][0]}
    assert hims.fhir_row(bundle)["text"] == TAIL
    item["subject"] = bad
    with pytest.raises(InputProblem):
        hims.fhir_row(bundle)


@pytest.mark.parametrize("raw,clipped", [
    ("No rash was reported.", "rash was reported."),
    ("The patient denied\nrash and nausea after medication.", "rash and nausea after medication."),
    ("Adverse reactions:\nNone documented.", "Adverse reactions:"),
    ("Dr. Example noted no rash.", "Example noted no rash."),
])
def test_complete_evidence_only(raw, clipped):
    note = raw + " " + TAIL
    facts = evidence.suggest(note, "pharma")
    assert facts["reported_events"] == [raw]
    facts["reported_events"] = [clipped]
    with pytest.raises(InputProblem):
        ai.validate_result(json.dumps(facts), note, "pharma")
    with pytest.raises(InputProblem):
        reviewed_output(note, "pharma", facts, Scrubber())


@pytest.mark.parametrize("phrase", ["Platelets 145000 cells per microliter.", "Metformin 500 mg orally."])
def test_ambiguity_requires_per_occurrence_resolution(phrase):
    data = {"text": "UHID: 500\n" + phrase + " Routine follow up in four weeks for treatment response.",
            "patient_id": "500", "manual_terms": []}
    row = revised_record(data, Scrubber())
    assert row["blocked"] and not row["candidate"]
    item, = row["questions"]
    for choice in ("mask", "clinical"):
        fixed = revised_record({**data, "decisions": {item["id"]: choice}}, Scrubber())
        assert fixed["candidate"] and not fixed["blocked"]
        assert (phrase in fixed["clean"]) == (choice == "clinical")
        assert fixed["clean"].startswith("UHID: <UHID>")


def test_legacy_and_modified_batches_refused_before_export(tmp_path, monkeypatch):
    target = tmp_path / "release.jsonl"
    old = tmp_path / "old"
    old.mkdir()
    (old / "deid_audit_report.json").write_text("{}")
    (old / "candidates.jsonl").write_text("")
    monkeypatch.setattr("builtins.input", lambda _: "APPROVE")
    with pytest.raises(InputProblem):
        app.review(old, target)
    batch_scrub.main([str(BASE / "examples/synthetic.jsonl"), str(tmp_path / "new")])
    with (tmp_path / "new/candidates.jsonl").open("a") as stream:
        stream.write(json.dumps(app.conversation(TAIL)) + "\n")
    with pytest.raises(InputProblem):
        app.review(tmp_path / "new", target, source=BASE / "examples/synthetic.jsonl")
    assert not target.exists()


@pytest.mark.parametrize("text", [
    "Age: 44  Patient Name: demo example",
    "Sex: F | Patient Name: demo example,Diagnosis: asthma",
    "Patient: demo example, DOB: 04/04/1989",
])
def test_inline_headers_keep_clinical_columns(text):
    row = inspect_record({"text": text + "\n" + TAIL}, Scrubber())
    assert "demo example" not in row["clean"]
    if "asthma" in text:
        assert "asthma" in row["clean"]
    assert row["candidate"]


def test_clinical_headings_and_reviewable_uncertain_phrase():
    row = inspect_record({"text": "Blood Pressure: 110/80\nSpouse Name: Mark Example\n" + TAIL}, Scrubber())
    assert "Mark" not in row["clean"] and "110/80" in row["clean"] and row["candidate"]
    data = {"text": "Possible Mixed Condition reported.\n" + TAIL, "manual_terms": []}
    row = revised_record(data, Scrubber())
    assert row["blocked"] and row["questions"]
    item, = row["questions"]
    kept = revised_record({**data, "decisions": {item["id"]: "clinical"}}, Scrubber())
    assert "Mixed Condition" in kept["clean"] and kept["candidate"]


def test_terminal_resolves_without_saving_raw_text(tmp_path, monkeypatch):
    raw = tmp_path / "note.txt"
    raw.write_text("UHID: 500\nName: Invented, Jamie\n" + TAIL)
    batch = tmp_path / "batch"
    with pytest.raises(SystemExit):
        batch_scrub.main([str(raw), str(batch)])
    assert not batch.exists()
    answers = iter(["CLINICAL", "COMPARED", "APPROVE"])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))
    batch_scrub.main([str(raw), str(batch), "--resolve"])
    for task in ("notes", "medications"):
        path = tmp_path / (task + ".jsonl")
        if task == "medications":
            monkeypatch.setattr("builtins.input", lambda prompt: "y" if "Keep" in prompt else "COMPARED" if "COMPARED" in prompt else "APPROVE")
        app.review(batch, path, task, source=raw)
        out = path.read_text()
        assert "500 mg" in out and "UHID: 500" not in out and "Jamie" not in out
    audit = (batch / "deid_audit_report.json").read_text()
    assert "clinical" in audit and "Jamie" not in audit and "500 mg" not in audit


def test_incomplete_ocr_and_csv_abort_batch(tmp_path, monkeypatch):
    from types import SimpleNamespace
    monkeypatch.setattr(batch_scrub.subprocess, "run", lambda *a, **kw: SimpleNamespace(stdout=b"\n"))
    for name, data in (("scan.jpg", b"synthetic"), ("bad.csv", b"text,extra\nOnly one column"), ("empty.jsonl", b"")):
        path = tmp_path / name
        path.write_bytes(data)
        with pytest.raises(SystemExit):
            batch_scrub.main([str(path), str(tmp_path / "batch")])
        assert not (tmp_path / "batch").exists()


def test_eponym_different_from_labelled_patient():
    row = {"text": "Patient: PARKINSON\nDiagnosis: Parkinson's disease. " + TAIL, "manual_terms": []}
    flagged = revised_record(row, Scrubber())
    q, = flagged["questions"]
    approved = revised_record({**row, "decisions": {q["id"]: "clinical"}}, Scrubber())
    assert approved["clean"].startswith("Patient: <PERSON>\nDiagnosis: Parkinson's disease.")


def test_birth_date_and_vitals_in_adjacent_fields():
    row = inspect_record({"text": "Name: Demo Example, BP: 120/80\nDOB: 1995-Jan-08\nDischarge Date: 2025-03-07\n" + TAIL}, Scrubber())
    assert row["candidate"] and "120/80" in row["clean"]
    assert "1995" not in row["clean"] and "Discharge Date: <DATE>" in row["clean"]


def test_shift_nonstandard_dates_consistently():
    from datetime import datetime
    clean, _ = Scrubber(key=bytes(range(32)), shift=True).scrub(
        "Admitted 24-Mar-2025\nReview 2025/03/25\nDischarged 26th March 2025", "synthetic")
    days = [datetime.strptime(v.split(" ", 1)[1], fmt) for v, fmt in zip(
        clean.splitlines(), ("%d-%b-%Y", "%Y/%m/%d", "%d %B %Y"))]
    assert days[0].day != 24 or days[0].month != 3
    assert (days[1] - days[0]).days == 1 and (days[2] - days[0]).days == 2


def test_receipt_for_confirmed_value_cannot_exempt_different_text():
    from src import release
    ranges = [[0, 3]]
    data = dict(risk_checks=dict.fromkeys(final_review.CHECKS, True),
                source="500 mg", note="500 mg", task="notes", compared=True, authorized=True, known=[], ranges=ranges,
                inspection=release.inspection(b"private", "500 mg", "500 mg", [], ranges))
    proof = release.review_token(b"private", data, comparing=True)
    for changed in [{"note": "500 mg", "ranges": [[0, 6]]}, {"note": "Bob etc", "ranges": ranges}]:
        with pytest.raises(InputProblem):
            release.review_token(b"private", {**data, **changed, "approval": proof})


def test_pdf_preserves_reviewed_dose_but_destroys_chart_number(tmp_path, monkeypatch):
    import pymupdf
    source = tmp_path / "original.pdf"
    with pymupdf.open() as doc:
        page = doc.new_page()
        page.insert_text((50, 80), "UHID: 500")
        page.insert_text((50, 110), TAIL)
        private, dose = page.search_for("500")
        doc.save(source)
    target = tmp_path / "review"
    with pytest.raises(SystemExit):
        batch_scrub.main([str(source), str(target), "--redact-pdf"])
    assert not target.exists()
    monkeypatch.setattr("builtins.input", lambda _: "CLINICAL")
    batch_scrub.main([str(source), str(target), "--redact-pdf", "--resolve"])
    with pymupdf.open(target / "unreviewed-pdfs/UNREVIEWED-000001.pdf") as result:
        assert not result[0].get_text()
        assert max(result[0].get_pixmap(clip=private + (2, 2, -2, -2)).samples) < 20
        pixels = result[0].get_pixmap(clip=dose).samples
        assert min(pixels) < 100 and max(pixels) == 255


@pytest.mark.parametrize("birth", ["Jan-15-1985", "2000年01月15日", "26 01 1980", "15. 01. 1983"])
def test_whole_labelled_birth_fields(birth):
    raw = f"DOB: {birth} | City: testville | BP: 135/80\n" + TAIL
    row = inspect_record({"text": raw}, Scrubber())
    assert row["candidate"] and row["clean"].split("|")[0].strip() == "DOB: <DATE>"
    assert "testville" not in row["clean"] and "135/80" in row["clean"]


@pytest.mark.parametrize("separator", ["\t", "  "])
def test_suspicion_never_overrides_a_known_identifier(separator):
    data = {"text": "Patient Name: Fake Name" + separator + "Phone: +91 98765 43210\n" + TAIL,
            "manual_terms": []}
    row = revised_record(data, Scrubber())
    decisions = {q["id"]: "clinical" for q in row["questions"]}
    approved = revised_record({**data, "decisions": decisions}, Scrubber())
    assert "Fake" not in approved["clean"] and "98765" not in approved["clean"]
    assert "Phone:" in approved["clean"]


def test_extra_blank_line_cannot_split_negation_or_qualification():
    passage = "The patient denied any history of\n\nrash after medication. However, causality was uncertain."
    assert evidence.suggest(passage, "pharma")["reported_events"] == [passage]


def test_fhir_numeric_subject_requires_review_when_repeated_in_dose():
    row = hims.fhir_row({"resourceType": "Observation", "status": "final",
                         "subject": {"reference": "Patient/500"}, "valueString": TAIL})
    result = inspect_record(row, Scrubber())
    assert result["blocked"] and result["candidate"] is None
    question, = result["questions"]
    assert question["value"] == "500"


def test_controlled_ocr_of_synthetic_report(tmp_path):
    import shutil
    import subprocess
    import pymupdf
    if not shutil.which("tesseract") or "eng" not in subprocess.check_output(
            ["tesseract", "--list-langs"], text=True).splitlines():
        pytest.skip("Local Tesseract and English data required")
    with pymupdf.open() as note:
        page = note.new_page(width=710, height=170)
        page.insert_text((25, 45), "Name: Invented, Jamie", fontsize=18)
        page.insert_text((25, 85), "The patient received metformin 500 mg for diabetes.", fontsize=18)
        page.insert_text((25, 125), "No adverse reactions were reported.", fontsize=18)
        page.get_pixmap(matrix=pymupdf.Matrix(3, 3)).save(tmp_path / "note.png")
    batch_scrub.main([str(tmp_path / "note.png"), str(tmp_path / "review")])
    text = (tmp_path / "review/review-000001.txt").read_text()
    assert "Jamie" not in text and "<PERSON>" in text
    assert "500 mg" in text and "No adverse reactions" in text
