"""Synthetic final comparison, revision and storage controls."""
import json
import os
from pathlib import Path

import pymupdf
import pytest

import app
import batch_scrub
import check_forms
from src import final_review, release, ui
from src.scrubber import InputProblem, Scrubber

CASES = Path(__file__).resolve().parents[1] / "examples" / "synthetic-hospital.jsonl"
PLACE = "the hamlet beyond the northern ferry stop"
TAIL = "Continue metformin 500 mg twice daily. No hypoglycaemia. Review in 48 hours."
NOTE = f"She lives in {PLACE}. {TAIL}"


def test_text_edit_never_releases_pdf_preview(tmp_path, monkeypatch, capsys):
    source, stage, target = tmp_path / "original.pdf", tmp_path / "batch", tmp_path / "approved.jsonl"
    with pymupdf.open() as doc:
        for line in [f"She lives in {PLACE}.", TAIL]:
            page = doc.new_page(width=600, height=180)
            page.insert_text((25, 60), line)
        doc.save(source)
    batch_scrub.main([str(source), str(stage), "--redact-pdf"])
    assert not list(stage.glob("*.pdf"))
    preview = stage / "unreviewed-pdfs/UNREVIEWED-000001.pdf"
    before = preview.read_bytes()
    assert "UNREVIEWED" in capsys.readouterr().out
    if os.name == "posix":
        assert preview.stat().st_mode & 0o777 == 0o600
        assert preview.parent.stat().st_mode & 0o777 == 0o700
    with pymupdf.open(preview) as doc:
        assert len(doc) == 2 and doc.metadata["title"] == "UNREVIEWED - DO NOT RELEASE"
        for page in doc:
            assert not page.get_text()
            # The notice is baked into the raster outside the original page.
            band = page.get_pixmap(clip=pymupdf.Rect(0, 180, 360, page.rect.height))
            r, g, b = band.pixel(2, 2)
            assert r > 100 and g < 40 and b < 40 and max(band.samples) > 240
    with pytest.raises(InputProblem, match="outside"):
        app.review(stage, preview.parent / "approved.jsonl", source=source)
    with pytest.raises(InputProblem, match="PDF release"):
        app.review(stage, tmp_path / "approved.PDF", source=source)
    with pytest.raises(InputProblem, match="PDF release"):
        app.review_direct(source, tmp_path / "approved.pdf")
    answers = iter(["EDIT", PLACE, "redact", "COMPARED", "APPROVE"])
    monkeypatch.setattr("builtins.input", lambda prompt: next(answers))
    app.review(stage, target, source=source)
    assert "UNREVIEWED PDF" in capsys.readouterr().out
    assert PLACE not in target.read_text() and "<PRIVATE>" in target.read_text()
    assert preview.read_bytes() == before and list(tmp_path.glob("*.pdf")) == [source]
    assert release.read_manifest(stage)[0]["pdf_preview"] == "unreviewed"
    audit = stage / "deid_audit_report.json"
    data = json.loads(audit.read_bytes())
    data["verified_rows"][0]["pdf_preview"] = "approved"
    audit.write_text(json.dumps(data))
    with pytest.raises(InputProblem):
        release.read_manifest(stage)


def test_unmarked_pdf_batches_need_reimport(tmp_path):
    (tmp_path / "deid_audit_report.json").write_text(json.dumps(
        dict(status="unreviewed", review_version=7, verified_rows=[{"blackout": True}])))
    with pytest.raises(InputProblem, match="predates"):
        release.read_manifest(tmp_path)


def test_hospital_cases_and_manual_expectations(tmp_path):
    assert check_forms.validate_site(CASES, Scrubber()) == 15
    case = json.loads(CASES.read_text(encoding="utf-8").splitlines()[0])
    site = tmp_path / "test.jsonl"
    for override in ({"review_edits": []}, {"review_edits": [{"text": PLACE, "action": "other"}]},
                     {"must_keep": ["94", "500 mg"]}):
        site.write_text(json.dumps({**case, **override}))
        with pytest.raises(ValueError, match="line 1|Line 1") as error:
            check_forms.validate_site(site, Scrubber())
        assert PLACE not in str(error.value)


def test_final_review_rebases_dose_exception_and_preserves_source():
    source = {"text": "UHID: 500\n📋 " + NOTE, "manual_terms": []}
    scrubber = Scrubber()
    row = ui.revised_record(source, scrubber)
    decision = {row["questions"][0]["id"]: "clinical"}
    edit = dict(start=row["clean"].index(PLACE), text=PLACE, action="area")
    with pytest.raises(InputProblem, match="Resolve"):
        ui.revised_record({**source, "edits": [edit]}, scrubber)
    result = ui.revised_record({**source, "decisions": decision, "edits": [edit]}, scrubber)
    assert result["candidate"] and result["status"] == "unreviewed"
    assert PLACE not in result["clean"] and "in a local area." in result["clean"] and TAIL in result["clean"]
    assert "".join(a + b for a, b, _ in result["parts"]) + result["tail"] == source["text"]
    start = result["clean"].index("500")
    assert result["ranges"] == [[start, start + 3]]
    with pytest.raises(InputProblem, match="clinical value"):
        ui.revised_record({**source, "decisions": decision,
                           "edits": [edit, dict(start=start, text="50", action="redact")]}, scrubber)
    with pytest.raises(InputProblem, match="selection changed"):
        ui.revised_record({**source, "decisions": decision, "edits": [edit, edit]}, scrubber)


@pytest.mark.parametrize("edits", [
    {"action": "redact"}, [None], [dict(start=0, text="She", action="free-form input")],
    [dict(start=True, text="h", action="area")], [dict(start=-1, text="She", action="adult")],
    [dict(start=0, text="She", action="area", new_text="leak")],
    [dict(start=0, text=NOTE, action="redact")], [dict(start=4, text=" ", action="redact")],
    [dict(start=0, text="She", action="area")] * 101,
])
def test_rejects_malformed_stale_or_too_short_changes(edits):
    with pytest.raises(InputProblem):
        ui.revised_record({"text": NOTE, "manual_terms": [], "edits": edits}, Scrubber())


def test_tag_boundaries_and_newly_introduced_contacts_are_rechecked():
    with pytest.raises(InputProblem, match="complete tag"):
        final_review.apply_edits("<UHID> " + NOTE, [], [dict(start=1, text="UHID", action="area")],
                                 Scrubber(), [])
    with pytest.raises(InputProblem, match="privacy check"):
        final_review.apply_edits("She@example.invalid. " + NOTE, [],
                                 [dict(start=0, text="She", action="adult")], Scrubber(), [])


@pytest.mark.parametrize("label", ["UH1D", "UHlD"])
def test_conflicting_ocr_identifiers_fail_closed(label):
    with pytest.raises(InputProblem, match="Conflicting patient IDs"):
        ui.inspect_record({"text": f"{label}: OCR-11\nUHID: OCR-12\n{TAIL}"}, Scrubber())


@pytest.mark.parametrize("staged", [True, False])
def test_cli_review_edits_require_recomparison(tmp_path, monkeypatch, capsys, staged):
    source = tmp_path / "original.txt"
    source.write_text(NOTE, encoding="utf-8")
    target = tmp_path / "result.jsonl"
    stage = tmp_path / "batch"
    answers = iter(["EDIT", PLACE, "redact", "UNDO", "EDIT", PLACE, "area", "COMPARED", "APPROVE"])
    monkeypatch.setattr("builtins.input", lambda prompt: next(answers))
    if staged:
        batch_scrub.main([str(source), str(stage)])
        app.review(stage, target, source=source)
        assert PLACE in (stage / "candidates.jsonl").read_text()
    else:
        app.review_direct(source, target)
    output = capsys.readouterr().out
    assert output.count("Could this still identify someone?") == 4
    assert all(label in output for label in final_review.CHECKS.values())
    assert str(target.resolve()) in output
    exported = json.loads(target.read_text())["conversations"][1]["content"]
    assert exported == NOTE.replace(PLACE, "a local area")
    answers = iter(["EDIT", PLACE, "redact", "APPROVE"])
    skipped = tmp_path / "skipped.jsonl"
    app.review_direct(source, skipped)
    assert not skipped.read_bytes()


def test_duplicate_phrase_changes_one_occurrence(monkeypatch):
    original = NOTE + " Return via " + PLACE + "."
    answers = iter(["EDIT", PLACE, "2", "redact", "COMPARED"])
    monkeypatch.setattr("builtins.input", lambda prompt: next(answers))
    changed, ranges = app.compare_version(1, original, original, [], Scrubber())
    assert not ranges and changed == NOTE + " Return via <PRIVATE>."


@pytest.mark.parametrize("options", [["--enable-ai-api"], ["--allow-ai", "Claude"], ["--allow-ai", "OpenAI"]])
def test_hospital_mode_refuses_provider_configuration(options, capsys):
    with pytest.raises(SystemExit) as exc:
        ui.main(["--hospital-mode", *options])
    assert exc.value.code == 2 and "Hospital mode disables" in capsys.readouterr().err


def test_no_grandfathered_review(tmp_path):
    (tmp_path / "deid_audit_report.json").write_text(json.dumps(
        dict(status="unreviewed", review_version=5, verified_rows=[])))
    with pytest.raises(InputProblem, match="predates"):
        release.read_manifest(tmp_path)
