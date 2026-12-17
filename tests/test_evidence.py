"""Synthetic regression tests for pharma evidence and extraction training."""
import csv
import io
import json
from zipfile import ZipFile

import pytest

import app
import batch_scrub
from src import ai, evidence
from src.export_medgemma import reviewed_output
from src.scrubber import InputProblem, Scrubber


DRUG = "The patient received metformin 500 mg twice daily for diabetes."
DENIAL = "No adverse reactions were reported."
NOTE = f"{DRUG} {DENIAL} No improvement was documented. Review in two weeks."


def test_medication_cues_keep_duration_and_lab_values_out_of_indications():
    note = ("Glucose was 110 mg/dL. Continue oral fluids. "
            "Oral amoxicillin was prescribed for five days. "
            "Amoxicillin was started for a dental infection.")
    facts = evidence.suggest(note, "pharma")
    assert facts["indications"] == ["Amoxicillin was started for a dental infection."]
    assert facts["regimens"] == ["Oral amoxicillin was prescribed for five days."]
    assert len(facts["medications"]) == 2


def test_research_only_contains_selected_quotations():
    facts = evidence.suggest(NOTE, "pharma")
    assert facts["reported_events"] == [DENIAL]
    assert facts["regimens"] == facts["medications"] == facts["indications"] == [DRUG]
    assert facts["outcomes"] == ["No improvement was documented."]
    assert facts["treatment_changes"] == []
    facts["outcomes"] = []
    result = reviewed_output(NOTE, "pharma", facts, Scrubber(), record=4)
    assert result["row"] == {"record": 4, **facts}
    rows = list(csv.DictReader(io.StringIO(result["header"] + result["csv"])))
    assert {"record": "4", "field": "reported_events", "evidence": DENIAL} in rows
    assert "improvement" not in json.dumps(result) and "two weeks" not in json.dumps(result)
    assert "conversations" not in result["row"]


def test_csv_formula_escape_keeps_json_exact():
    quote = '=SUM(1,2) "quoted"'
    facts = {k: [] for k in evidence.PHARMA}
    facts["outcomes"] = [quote]
    result = reviewed_output(NOTE + "\n" + quote, "pharma", facts, Scrubber())
    assert result["row"]["outcomes"] == [quote]
    assert next(csv.reader(io.StringIO(result["csv"])))[2] == "'" + quote


@pytest.mark.parametrize("task", ["clinical", "medications"])
def test_training_prompts_match_verified_response(task):
    profile = evidence.profile_for(task)
    facts = evidence.suggest(NOTE, profile)
    pair = reviewed_output(NOTE, task, facts, Scrubber())["row"]["conversations"]
    assert [m["role"] for m in pair] == ["user", "assistant"]
    assert pair[0]["content"] == ai.prompt(NOTE, profile)
    assert json.loads(pair[1]["content"]) == facts
    assert ai.validate_result(pair[1]["content"], NOTE, profile) == facts


@pytest.mark.parametrize("quote", ["Invented symptom", "", "   ", 1])
def test_rejects_unverified_research(quote):
    facts = evidence.suggest(NOTE, "pharma")
    facts["outcomes"] = [quote]
    with pytest.raises(InputProblem):
        reviewed_output(NOTE, "pharma", facts, Scrubber())


def test_rejects_empty_malformed_or_identifying_export():
    with pytest.raises(InputProblem):
        reviewed_output(NOTE, "pharma", {k: [] for k in evidence.PHARMA}, Scrubber())
    with pytest.raises(InputProblem):
        reviewed_output(NOTE, "unknown", {}, Scrubber())
    with pytest.raises(InputProblem):
        reviewed_output(NOTE, "clinical", evidence.suggest(NOTE, "pharma"), Scrubber())
    with pytest.raises(InputProblem):
        reviewed_output("Short", "pharma", {}, Scrubber())
    facts = evidence.suggest(NOTE, "pharma")
    extra = "Contact demo@example.invalid."
    # A research extract has no reason to export unrelated narrative.
    output = reviewed_output(NOTE + " " + extra, "pharma", facts, Scrubber())
    assert "demo@example" not in str(output)
    with pytest.raises(InputProblem, match="identifiers"):
        reviewed_output(NOTE + " " + extra, "medications", facts, Scrubber())
    facts["outcomes"] = [extra]
    with pytest.raises(InputProblem, match="identifiers"):
        reviewed_output(NOTE + " " + extra, "pharma", facts, Scrubber())
    with pytest.raises(InputProblem, match="identifiers"):
        reviewed_output(NOTE, "pharma", evidence.suggest(NOTE, "pharma"), Scrubber(),
                        known=[["MANUAL", "metformin"]])


def test_ai_preview_bound_to_profile_and_skill():
    checked = ai.check(NOTE, [], Scrubber(), b"secret", "pharma")
    assert "reported_events" in checked["preview"]
    assert ai.checked_note({**checked, "profile": "pharma"}, b"secret") == NOTE
    with pytest.raises(InputProblem):
        ai.checked_note({**checked, "profile": "clinical"}, b"secret")
    with pytest.raises(InputProblem):
        ai.validate_result(json.dumps(evidence.suggest(NOTE, "clinical")), NOTE, "pharma")
    with pytest.raises(InputProblem):
        ai.check(NOTE, [], Scrubber(), b"secret", "unregistered")
    with ZipFile(io.BytesIO(ai.skill_archive("pharma"))) as archive:
        assert archive.namelist() == ["wardnote-pharma/SKILL.md"]
        assert ai.PHARMA_INSTRUCTIONS in archive.read(archive.namelist()[0]).decode()
    assert "ticket" not in ai.check(NOTE + " demo@example.invalid", [], Scrubber(), b"secret", "pharma")


@pytest.mark.parametrize("task,extension", [("pharma", "csv"), ("pharma", "json"), ("clinical", "jsonl"),
                                            ("medications", "jsonl")])
def test_cli_keeps_review_decisions_separate(tmp_path, monkeypatch, task, extension):
    source = tmp_path / "input.jsonl"
    source.write_text((json.dumps({"text": NOTE}) + "\n") * 2)
    batch_scrub.main([str(source), str(tmp_path / "batch")])
    output = tmp_path / ("approved." + extension)
    choices = iter(["COMPARED", "APPROVE", "COMPARED", ""])
    monkeypatch.setattr("builtins.input", lambda question: "y" if "Keep" in question else next(choices))
    app.review(tmp_path / "batch", output, task, source=source)
    if extension == "csv":
        rows = list(csv.DictReader(io.StringIO(output.read_text())))
        assert {r["record"] for r in rows} == {"1"}
        assert any(r["evidence"] == DENIAL for r in rows)
    elif extension == "json":
        item, = json.loads(output.read_text())
        assert item["record"] == 1 and item["reported_events"] == [DENIAL]
    else:
        row = json.loads(output.read_text())
        labels = json.loads(row["conversations"][1]["content"])
        assert labels == evidence.suggest(NOTE, evidence.profile_for(task))
