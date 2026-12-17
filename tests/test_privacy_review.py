"""Synthetic patient review, data minimization and private staging."""
import json
import os
from pathlib import Path

import pytest

import app
import batch_scrub
import check_forms
from src import ai, release
from src.scrubber import InputProblem, Scrubber
from src.ui import extract, inspect_record, revised_record


SITE = Path(__file__).resolve().parents[1] / "examples/synthetic-site.jsonl"
TAIL = "The patient continued metformin 500 mg for diabetes. No adverse reactions were reported."


@pytest.mark.parametrize("line", SITE.read_text(encoding="utf-8").splitlines())
def test_synthetic_language_and_context_checks(line):
    case = json.loads(line)
    result = inspect_record(case, Scrubber())
    assert result["status"] == "unreviewed"
    assert all(t not in result["clean"] for t in case["must_mask"])
    assert all(t in result["clean"] for t in case["must_keep"])
    if case["expected"] == "blocked":
        assert result["blocked"] and not result["candidate"]
        assert result["questions"] and not result["residual"]
        decisions = {q["id"]: "mask" for q in result["questions"]}
        result = revised_record({**case, "manual_terms": [], "decisions": decisions}, Scrubber())
    assert result["candidate"] == {"text": result["clean"].strip(), "status": "unreviewed"}
    assert all(t not in result["clean"] for t in case["must_mask"])
    assert all(t in result["clean"] for t in case["must_keep"])


def test_site_check_fails_on_local_blind_spot_without_printing_input(tmp_path):
    path = tmp_path / "site.jsonl"
    path.write_text(json.dumps({"text": TAIL + " Returned to imaginaryville.", "must_mask": ["imaginaryville"],
                                "must_keep": ["500 mg"], "expected": "unreviewed"}))
    with pytest.raises(ValueError) as error:
        check_forms.validate_site(path, Scrubber())
    assert "imaginaryville" not in str(error.value)
    assert check_forms.validate_site(path, Scrubber(["imaginaryville"])) == 1


def test_cli_unreviewed_staging_and_required_comparison(tmp_path, monkeypatch, capsys):
    source = tmp_path / "record.txt"
    name = "Fiction Example"
    source.write_text(f"Name: {name}\n" + TAIL)
    stage = tmp_path / "stage"
    batch_scrub.main([str(source), str(stage)])
    assert json.loads((stage / "candidates.jsonl").read_bytes())["status"] == "unreviewed"
    assert "conversations" not in (stage / "candidates.jsonl").read_text()
    assert name not in (stage / "deid_audit_report.json").read_text()
    if os.name == "posix":
        assert stage.stat().st_mode & 0o077 == 0
        assert not any(path.stat().st_mode & 0o077 for path in stage.iterdir())
    out = tmp_path / "export.jsonl"
    with pytest.raises(InputProblem, match="--source"):
        app.review(stage, out)
    assert not out.exists()
    monkeypatch.setattr("builtins.input", lambda _: "APPROVE")
    app.review(stage, tmp_path / "uncompared.jsonl", source=source)
    assert not (tmp_path / "uncompared.jsonl").read_bytes()
    prompts = capsys.readouterr().out
    assert name in prompts and "<PERSON>" in prompts and "persist" in prompts
    answers = iter(["COMPARED", "APPROVE"])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))
    app.review(stage, out, source=source)
    assert name not in out.read_text() and TAIL in out.read_text()
    assert (stage / "candidates.jsonl").is_file()
    if os.name == "posix":
        assert out.stat().st_mode & 0o077 == 0


def test_source_mismatch_after_approval_never_publishes_partial_batch(tmp_path, monkeypatch):
    path = tmp_path / "cases.jsonl"
    stage, out = tmp_path / "stage", tmp_path / "result.jsonl"
    def write(text):
        path.write_text("".join(json.dumps({"text": t}) + "\n" for t in ("short", TAIL, text)))
    write(TAIL + " Follow up in two weeks.")
    batch_scrub.main([str(path), str(stage)])
    write(TAIL + " Different visit.")
    answers = iter(["COMPARED", "APPROVE"])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))
    with pytest.raises(InputProblem, match="source mismatch"):
        app.review(stage, out, source=path)
    assert not out.exists() and not list(tmp_path.glob(".wardnote-*"))


def test_previous_format_requires_reimport(tmp_path):
    (tmp_path / "deid_audit_report.json").write_text('{"review_version":3,"verified_rows":[]}')
    with pytest.raises(InputProblem, match="predates"):
        release.read_manifest(tmp_path)


def test_wrong_chart_with_identical_narrative_is_rejected(tmp_path):
    source = tmp_path / "record.jsonl"
    stage, out = tmp_path / "stage", tmp_path / "out.jsonl"
    source.write_text(json.dumps({"patient_id": "DEMO-1", "text": TAIL}))
    batch_scrub.main([str(source), str(stage)])
    source.write_text(json.dumps({"patient_id": "DEMO-2", "text": TAIL}))
    with pytest.raises(InputProblem, match="source mismatch"):
        app.review(stage, out, source=source)
    assert not out.exists()


def test_excerpts_use_original_position_of_identical_doses():
    note = "One dose of 500 mg. One dose of 500 mg. Return for reassessment."
    i = note.rindex("500")
    first, first_ranges = ai.excerpts(note, [0], [[i, i+3]])
    second, second_ranges = ai.excerpts(note, [1], [[i, i+3]])
    assert first == second and not first_ranges
    assert second_ranges == [[12, 15]]
    known = [["UHID", "500"]]
    assert ai.privacy_findings(first, known, Scrubber(), first_ranges)["findings"]
    assert not ai.privacy_findings(second, known, Scrubber(), second_ranges)["findings"]
    with pytest.raises(InputProblem):
        ai.excerpts("Single complete sentence.", [0], [])


def test_private_upload_directory_cleans_up_after_failure_and_success(tmp_path):
    private = tmp_path / "protected"
    private.mkdir(mode=0o700)
    extract(json.dumps({"text": TAIL}).encode(), ".jsonl", Scrubber(), "eng", private_dir=private)
    assert not list(private.iterdir())
    with pytest.raises(InputProblem):
        extract(b"{}", ".json", Scrubber(), "eng", private_dir=private)
    assert not list(private.iterdir())
    if os.name == "posix":
        private.chmod(0o755)
        with pytest.raises(InputProblem, match="owner-only"):
            extract(TAIL.encode(), ".txt", Scrubber(), "eng", private_dir=private)


def test_pasted_text_never_creates_a_temporary_file(monkeypatch):
    def fail(**_):
        pytest.fail("Unexpected temporary directory for plain text")
    monkeypatch.setattr("src.ui.tempfile.TemporaryDirectory", fail)
    record, = extract(TAIL.encode(), ".txt", Scrubber(), "eng")
    assert record["clean"] == TAIL


@pytest.mark.parametrize("passage", ["ravi sharma", "ravi sharma developed fever."])
def test_short_selected_passage_with_lowercase_name_fails_rescan(passage):
    result = ai.check(passage, [], Scrubber(), b"local")
    assert result["findings"] and "preview" not in result


def test_unlisted_occupation_and_age_need_independent_review():
    row = inspect_record({"text": "A 42-year-old marine biologist presented with fever. " + TAIL}, Scrubber())
    assert row["blocked"] and not row["candidate"]
    assert [q["value"] for q in row["questions"]] == ["42", "marine biologist"]
    assert "marine biologist" not in row["clean"] and "presented with fever" in row["clean"]
