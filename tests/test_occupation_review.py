"""Synthetic occupation and age regressions, including partial review and private export."""
import json
from pathlib import Path
import subprocess
import sys

import pytest

import app
import batch_scrub
from src import ai, release
from src.scrubber import InputProblem, Scrubber
from src.ui import inspect_record, revised_record

CLINICAL = "Continue metformin 500 mg daily. No adverse reactions were reported."
SOURCE = "The patient, aged 94, is a retired lighthouse keeper. " + CLINICAL


@pytest.mark.parametrize("opening,role", [
    ("A 97-year-old retired lighthouse keeper.", "lighthouse keeper"),
    ("A 91-year-old woman is the only lighthouse keeper in her village.", "lighthouse keeper"),
    ("A 94-year-old man, a retired bell maker, presented with a cough.", "bell maker"),
    ("Age: 92\nOccupation: lighthouse keeper\nDose: 500 mg", "lighthouse keeper"),
    ("Age 45 years. She works as an air traffic controller.", "air traffic controller"),
    ("The patient, aged 98, is a retired elephant trainer.", "elephant trainer"),
    ("The retired elephant trainer, aged 92, reported fever.", "elephant trainer"),
    ("A 91-year-old retired lighthouse keeper living in a village reported fever.", "lighthouse keeper"),
    ("A 92-year-old male, retired school principal with cough.", "school principal"),
    ("A 92 year old aeronautical engineer on follow-up for hypertension.", "aeronautical engineer"),
    ("93F retired schoolteacher with a cough.", "schoolteacher"),
    ("Age: 97\nProfession: chief pilot\nDrug name: metformin", "chief pilot"),
    ("A 98-year-old retired pilot returned for a review.", "pilot"),
    ("A 91-year-old retired lighthouse\nkeeper attended for review.", "lighthouse\nkeeper"),
    ("The only cathedral organ tuner in the region is 94 years old.", "cathedral organ tuner"),
    ("The patient is 88 years old. He is the district's only master glassblower.", "glassblower"),
    ("Patient, 98 years old. Previously a rocket scientist. Has mild cough.", "rocket scientist"),
    ("A 91‑year‑old handloom designer attended for observation.", "handloom designer"),
    ("Age: 46\nJob title: textile conservator", "textile conservator"),
    ("A 92-year-old retired judge of the high court from the coast.", "judge of the high court"),
])
def test_masking_only_age_still_blocks_occupation(opening, role):
    record = {"text": opening + "\n" + CLINICAL, "manual_terms": []}
    scrubber = Scrubber()
    first = inspect_record(record, scrubber)
    entries = first["questions"]
    age_only = {q["id"]: "mask" for q in entries if q["kind"] == "AGE"}
    assert age_only and any(q["kind"] in {"OCCUPATION", "DESCRIPTOR"} for q in entries)
    partial = revised_record({**record, "decisions": age_only}, scrubber)
    assert partial["blocked"] and partial["candidate"] is None
    all_masked = {q["id"]: "mask" for q in entries}
    final = revised_record({**record, "decisions": all_masked}, scrubber)
    assert final["candidate"] and final["status"] == "unreviewed"
    for result in (first, partial, final):
        assert role.casefold() not in result["clean"].casefold()
        assert CLINICAL in result["clean"]
    assert not ai.privacy_findings(final["clean"], [], scrubber)["findings"]


@pytest.mark.parametrize("source", [
    "Occupation: lighthouse keeper",
    "The patient works as a lighthouse keeper.",
    "She is the sole lighthouse keeper in the district.",
    "A <AGE>-year-old lighthouse keeper.",
    "A <AGE>-year-old retired lighthouse keeper.",
    "Age: <AGE>\nProfession: lighthouse keeper",
])
def test_occupation_scan_independent_of_visible_age(source):
    result = ai.check(source, [], Scrubber(), b"local")
    assert result["findings"] and "preview" not in result and "ticket" not in result
    assert "lighthouse keeper" not in result["suggested"]


def test_nested_job_and_repeated_title_cannot_be_reclassified_as_clinical():
    record = {"text": SOURCE + " The LIGHTHOUSE KEEPER returned later.", "manual_terms": []}
    review = inspect_record(record, Scrubber())
    assert "keeper" not in review["clean"].lower()
    jobs = [q for q in review["questions"] if q["kind"] == "OCCUPATION"]
    assert len(jobs) == 2
    for q in jobs:
        with pytest.raises(InputProblem, match="occupation"):
            revised_record({**record, "decisions": {q["id"]: "clinical"}}, Scrubber())


@pytest.mark.parametrize("clinical", [
    "Temperature: 98 F with chills.",
    "Age: 52 years. Review by surgeon tomorrow.",
    "Patient aged 73 years, former smoker, on treatment.",
    "Age: 63 years. The only medication is paracetamol.",
    "A 42-year-old patient with mild fever. The only symptom was a cough.",
    "A 34-year-old woman was admitted for chest pain.",
    "Review by the nurse and occupational therapist tomorrow.",
])
def test_clinical_controls(clinical):
    text = clinical + " " + CLINICAL
    row = inspect_record({"text": text}, Scrubber())
    assert row["candidate"] and row["clean"] == text


def test_direct_and_staged_terminal_exports_have_same_safeguards(tmp_path, monkeypatch):
    source = tmp_path / "input.txt"
    source.write_text(SOURCE)
    staging, reviewed, direct = (tmp_path / name for name in ("staging", "reviewed.jsonl", "direct.jsonl"))
    with pytest.raises(SystemExit):
        batch_scrub.main([str(source), str(staging)])
    assert not staging.exists()
    answers = iter(["MASK", "MASK", "COMPARED", "APPROVE"])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))
    batch_scrub.main([str(source), str(staging), "--resolve"])
    for artifact in staging.iterdir():
        assert "keeper" not in artifact.read_text()
    app.review(staging, reviewed, source=source)
    cli = subprocess.run([sys.executable, str(Path(app.__file__)), "review-direct", str(source), str(direct)],
                         text=True, input="MASK\nMASK\nCOMPARED\nAPPROVE\n", capture_output=True, check=True)
    assert "lighthouse keeper" in cli.stdout.split("Proposed output")[0]
    assert "keeper" not in cli.stdout.split("Proposed output")[1]
    assert direct.read_bytes() == reviewed.read_bytes()
    assert CLINICAL in direct.read_text() and "keeper" not in direct.read_text()
    assert set(tmp_path.iterdir()) == {source, staging, reviewed, direct}
    with pytest.raises(InputProblem, match="original"):
        app.review_direct(staging / "candidates.jsonl", tmp_path / "wrong.jsonl")


def test_direct_review_cancelled_mid_batch_cleans_up(tmp_path, monkeypatch):
    source = tmp_path / "visits.jsonl"
    source.write_text("".join(json.dumps({"text": text}) + "\n" for text in (CLINICAL, SOURCE)))
    answers = iter(["COMPARED", "APPROVE", "MASK", "CLINICAL"])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))
    with pytest.raises(InputProblem, match="occupation"):
        app.review_direct(source, tmp_path / "out.jsonl")
    assert list(tmp_path.iterdir()) == [source]


def test_previous_090_review_files_need_original_source(tmp_path):
    (tmp_path / "deid_audit_report.json").write_text(
        json.dumps({"review_version": 4, "status": "unreviewed", "verified_rows": []}))
    with pytest.raises(InputProblem, match="predates"):
        release.read_manifest(tmp_path)


def test_occupation_blackout_covers_glyphs_and_preserves_clinical_dose(tmp_path, monkeypatch):
    import pymupdf
    source = tmp_path / "demo.pdf"
    with pymupdf.open() as doc:
        page = doc.new_page()
        page.insert_text((30, 40), "Age: 97")
        page.insert_text((30, 68), "Occupation: lighthouse keeper")
        page.insert_text((30, 96), CLINICAL)
        job = page.search_for("lighthouse keeper")[0]
        dose = page.search_for("500 mg")[0]
        doc.save(source)
    monkeypatch.setattr("builtins.input", lambda _: "MASK")
    folder = tmp_path / "output"
    batch_scrub.main([str(source), str(folder), "--resolve", "--redact-pdf"])
    with pymupdf.open(folder / "unreviewed-pdfs/UNREVIEWED-000001.pdf") as redacted:
        page = redacted[0]
        assert max(page.get_pixmap(clip=job + (2, 2, -2, -2)).samples) < 20
        assert min(page.get_pixmap(clip=dose).samples) < 100


@pytest.mark.parametrize("field", ["Occupation -", "Job title:", "Profession:"])
def test_occupation_field_ends_before_the_clinical_clause(field):
    text = f"Age: 93. {field} glass artist taking metformin 500 mg daily. No adverse reactions were reported."
    row = inspect_record({"text": text}, Scrubber())
    assert row["blocked"] and "glass artist" not in row["clean"]
    assert "taking metformin 500 mg daily. No adverse reactions were reported." in row["clean"]


@pytest.mark.parametrize("suffix", [".csv", ".jsonl"])
def test_structured_job_hints_do_not_copy_unrelated_columns(suffix):
    import csv
    import io
    from src.ui import extract
    source = {"text": "Age: 61. A referral for the mosaicist arrived today. " + CLINICAL,
              "Occupation": "mosaicist", "job_title": "unrelated private title"}
    if suffix == ".csv":
        output = io.StringIO()
        writer = csv.DictWriter(output, fieldnames=list(source))
        writer.writeheader()
        writer.writerow(source)
        text = output.getvalue()
    else:
        text = json.dumps(source)
    row, = extract(text.encode(), suffix, Scrubber(), "eng")
    assert "unrelated private title" not in json.dumps(row)
    assert {q["kind"] for q in row["questions"]} == {"OCCUPATION", "AGE"}
    decisions = {q["id"]: "mask" for q in row["questions"]}
    result = revised_record({"text": source["text"], "manual_terms": [], "decisions": decisions,
                             "source_terms": json.loads(json.dumps(row["source_terms"]))}, Scrubber())
    assert result["candidate"] and "mosaicist" not in result["clean"] and CLINICAL in result["clean"]


@pytest.mark.parametrize("template", [
    "A 95-year-old {}.",
    "The patient is 95 years old. She works as a {}.",
    "The patient, aged 95, is a retired {}.",
    "The {} aged 95 reported cough.",
    "Occupation: {}\nAge: 95",
    "Age: 95 | Profession: {} | Dose: 500 mg",
    "The {}, aged 95, reported cough.",
    "Age 95. The patient was a {}.",
    "A 95-year-old woman, the only {} in the village.",
    "95F, retired {} with fever.",
    "Occupation:\n{}\nAge: 95",
    "A 95-year-old {} presented with fever.",
    "Age: 95. A retired {} arrived.",
    "95-year-old patient admitted with fever. She is a {}.",
    "A 95-year-old with cough. The patient is a retired {}.",
])
@pytest.mark.parametrize("title", [
    "marine biologist", "lighthouse keeper", "organ tuner", "mountain rescue pilot",
    "clockmaker", "mosaicist", "master harpsichord restorer", "elephant trainer",
])
def test_age_and_title_wording_matrix(template, title):
    scrubber = Scrubber()
    record = {"text": template.format(title) + "\n" + CLINICAL}
    initial = inspect_record(record, scrubber)
    age = {q["id"]: "mask" for q in initial["questions"] if q["kind"] == "AGE"}
    assert age, initial["clean"]
    partial = inspect_record(record, scrubber, decisions=age)
    assert partial["blocked"] and partial["candidate"] is None
    resolved = {q["id"]: "mask" for q in initial["questions"]}
    final = inspect_record(record, scrubber, decisions=resolved)
    assert final["candidate"] and not final["blocked"]
    for row in (initial, partial, final):
        assert title not in row["clean"] and "95" not in row["clean"] and CLINICAL in row["clean"]
