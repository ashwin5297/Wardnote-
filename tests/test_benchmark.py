"""All benchmark exercises use fictional input."""
import copy
import json

import pytest

from src import benchmark as bench
from src.scrubber import Scrubber
from src.ui import ReviewServer, inspect_record


@pytest.fixture(scope="module")
def cases():
    return {row["case_id"]: row for row in bench.load_cases(
        bench.DATA / "cases.jsonl", json.loads((bench.DATA / "schema.json").read_bytes()))}


def test_schema_matches_final_review():
    schema = json.loads((bench.DATA / "schema.json").read_bytes())
    assert set(schema["properties"]["review_edits"]["items"]["properties"]["action"]["enum"]) == set(bench.REPLACEMENTS)


def test_checks_are_deterministic_and_cover_all_suites(capsys):
    bench.main(["--validate-only", "--json"])
    assert json.loads(capsys.readouterr().out) == {"validated": 42}
    bench.main(["--check", "--json"])
    output = capsys.readouterr().out
    assert output == (bench.DATA / "expected.json").read_text(encoding="utf-8")
    report = json.loads(output)
    assert set(report["suites"]) == {"site", "hospital", "multilingual", "challenge"}
    assert report["totals"]["initial_candidates_with_gaps"] > 0
    assert report["totals"]["scripted_failures"] == report["totals"]["unexpected_status"] == 0
    assert "SYN-900" not in output and "winter boat race" not in output


@pytest.mark.parametrize("change", [
    {"synthetic": False}, {"synthetic": 1}, {"schema_version": True}, {"schema_version": 1.0},
    {"suite": "unregistered"}, {"text": "tiny"}, {"clinical": []}, {"sensitive": []},
    {"patient": "PRIVATE"}, {"case_id": "unknown\n"}, {"expected": "approved"},
    {"clinical": [{"start": 0, "value": "Does not occur"}]},
    {"sensitive": [{"start": -1, "value": "x"}]},
    {"sensitive": [{"start": 0.0, "value": "UHID"}]},
    {"sensitive": [{"start": 6, "value": "100"}, {"start": 7, "value": "00"}]},
    {"clinical": [{"start": 6, "value": "100"}]},
    {"confirm_clinical": [{"start": 6, "value": "100"}]},
    {"review_edits": [{"text": "100", "action": "area"}]},
    {"review_edits": [{"text": "No rash.", "action": "redact"}]},
])
def test_bad_annotations_rejected(cases, change, tmp_path, capsys):
    path = tmp_path / "PRIVATE"
    path.write_text(json.dumps({**cases["repeat-dose"], **change}))
    with pytest.raises(SystemExit) as failure:
        bench.main(["--cases", str(path), "--validate-only"])
    log = capsys.readouterr()
    assert failure.value.code == 2 and not log.out and "line 1" in log.err
    assert "PRIVATE" not in log.err and "Aspirin" not in log.err


@pytest.mark.parametrize("content", [
    b"", b"\xff", b'{"PRIVATE":1,"PRIVATE":2}', b'{"PRIVATE":NaN}', b"PRIVATE", b"\n", b"x" * 4194305,
], ids=["empty", "encoding", "duplicate-key", "nan", "malformed", "blank-line", "too-large"])
def test_invalid_input_never_echoed(tmp_path, capsys, content):
    path = tmp_path / "PRIVATE"
    path.write_bytes(content)
    with pytest.raises(SystemExit) as failure:
        bench.main(["--cases", str(path)])
    assert failure.value.code == 2 and "PRIVATE" not in capsys.readouterr().err


@pytest.mark.parametrize("duplicate", ["case_id", "text"])
def test_duplicate_case_identity_rejected(tmp_path, cases, duplicate):
    a, b = cases["site-01"], cases["site-02"]
    other = dict(b, case_id=a["case_id"]) if duplicate == "case_id" else dict(a, case_id=b["case_id"])
    path = tmp_path / "synthetic"
    path.write_text(json.dumps(a) + "\n" + json.dumps(other))
    with pytest.raises(SystemExit) as failure:
        bench.main(["--cases", str(path)])
    assert failure.value.code == 2


def test_occurrence_scoring_partial_masks_and_clinical_collision(cases):
    case = cases["repeat-dose"]
    scores = bench.evaluate(case, Scrubber())
    assert scores["initial_fully_masked"] == 2
    assert scores["initial_clinical_intact"] == 2
    assert scores["scripted_fully_masked"] == 2
    assert scores["scripted_clinical_intact"] == 3
    assert not scores["scripted_failures"]
    # Third character of the first identifier survives. Second ID fully masked.
    positions = list(range(len(case["text"])))
    for span in case["sensitive"]:
        start = span["start"]
        positions[start:start+3] = [None] * 3
    positions[8] = 8
    assert bench.score(case, positions) == (1, 3)


def test_initial_gap_stays_visible_until_an_explicit_edit(cases, tmp_path, capsys):
    case = copy.deepcopy(cases["unusual-home"])
    proposal = inspect_record(case, Scrubber())
    assert not proposal["blocked"] and "cottage" in proposal["place_cues"]
    assert proposal["candidate"]["status"] == "unreviewed"
    case["review_edits"].clear()
    path = tmp_path / "synthetic"
    path.write_text(json.dumps(case))
    with pytest.raises(SystemExit) as failure:
        bench.main(["--cases", str(path), "--json"])
    assert failure.value.code == 1
    output = capsys.readouterr().out
    report = json.loads(output)
    assert report["dataset"] == "custom" and "sha256" not in output
    assert report["totals"]["scripted_failures"] == 1
    assert "wind farm" not in output and "SIM-008" not in output
    with pytest.raises(SystemExit) as failure:
        bench.main(["--cases", str(path), "--check"])
    assert failure.value.code == 2


def test_changed_status_and_frozen_report_fail(cases, monkeypatch, tmp_path):
    path = tmp_path / "synthetic"
    path.write_text(json.dumps({**cases["repeat-name"], "expected": "blocked"}))
    with pytest.raises(SystemExit) as failure:
        bench.main(["--cases", str(path)])
    assert failure.value.code == 1
    for name in ("schema.json", "cases.jsonl"):
        (tmp_path / name).write_bytes((bench.DATA / name).read_bytes())
    (tmp_path / "expected.json").write_text("{}")
    monkeypatch.setattr(bench, "DATA", tmp_path)
    with pytest.raises(SystemExit) as failure:
        bench.main(["--check"])
    assert failure.value.code == 1


def test_benchmark_and_review_server_keep_unexpected_errors_private(monkeypatch, capsys):
    def broken(*args, **kwargs):
        raise RuntimeError("SYNTHETIC-PRIVATE")

    monkeypatch.setattr(bench, "inspect_record", broken)
    with pytest.raises(SystemExit) as failure:
        bench.main(["--check"])
    assert failure.value.code == 2
    with ReviewServer(0, Scrubber(), "eng") as server:
        try:
            broken()
        except RuntimeError:
            server.handle_error(None, ("127.0.0.1", 1))
    log = capsys.readouterr()
    assert "Local request failed" in log.err and "unable to reproduce review" in log.err
    assert not log.out and "SYNTHETIC-PRIVATE" not in log.err and "Traceback" not in log.err
