"""Synthetic multilingual forms and their local, per-revision review."""
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

import app
import batch_scrub
import check_forms
from src import final_review
from src.languages import LANGUAGES
from src.scrubber import InputProblem, Scrubber
from src.ui import inspect_record, revised_record

FIXTURE = Path(__file__).resolve().parents[1] / "examples" / "synthetic-languages.jsonl"
CASES = {c["case_id"]: c for c in map(json.loads, FIXTURE.read_text(encoding="utf-8").splitlines())}


def test_all_languages_have_a_checked_form():
    assert set(CASES) == set(LANGUAGES) == {"en", "zh", "hi", "es", "ar", "fr", "bn", "pt", "id", "ur"}
    assert check_forms.validate_site(FIXTURE, Scrubber()) == 10


@pytest.mark.parametrize("code", LANGUAGES)
def test_multilingual_review_and_generalization(code, monkeypatch, capsys):
    words, case = LANGUAGES[code], CASES[code]
    assert set(words["checks"]) == set(final_review.CHECKS)
    assert set(words["replacements"]) == set(final_review.REPLACEMENTS)
    assert words["dir"] == ("rtl" if code in ("ar", "ur") else "ltr")
    scrubber = Scrubber()
    row = inspect_record(case, scrubber)
    assert {q["kind"] for q in row["questions"]} == {"AGE", "OCCUPATION"}
    assert all(row["counts"][kind] for kind in ("PERSON", "UHID", "ADDRESS", "PHONE", "DATE"))
    decisions = {q["id"]: "mask" for q in row["questions"]}
    place = case["review_edits"][0]["text"]
    assert row["place_cues"] and place in row["clean"]
    edit = dict(text=place, action="area", start=row["clean"].index(place), language=code)
    revised = revised_record({**case, "manual_terms": [], "decisions": decisions, "edits": [edit]}, scrubber)
    note = revised["clean"]
    assert revised["candidate"] and words["replacements"]["area"] in note
    assert not any(t in note for t in case["must_mask"])
    assert all(t in note for t in case["must_keep"])
    # The same text and choices must have the same result in a terminal.
    answers = iter(["EDIT", place, "area", "COMPARED"])
    monkeypatch.setattr("builtins.input", lambda prompt: next(answers))
    assert app.compare_version(1, case["text"], row["clean"], [], scrubber, code) == (note, [])
    assert words["title"] in capsys.readouterr().out


@pytest.mark.parametrize("damage", ["रोगी आईडी: ॥॥-0॥-9॥", "রোগীর নম্বর: [10-00-91",
                                    "رقم الملف الطبي: 1-91](]-لالا", "MRN: ", "患者编号：EX-99$77"])
def test_broken_ocr_identifier_stops_import(tmp_path, monkeypatch, damage):
    sample = damage + "\nNo rash. Continue metformin 500 mg. Return in 48 hours."
    monkeypatch.setattr(batch_scrub.subprocess, "run", lambda *a, **kw: SimpleNamespace(
        stdout=sample.encode(), stderr=b""))
    with pytest.raises(InputProblem, match="Unreadable chart") as error:
        list(batch_scrub.records(tmp_path / "generated.png", "eng"))
    assert damage not in str(error.value)


def test_incomplete_local_ocr_packs_cannot_silently_fall_back(tmp_path, monkeypatch):
    monkeypatch.setattr(batch_scrub.subprocess, "run", lambda *a, **kw: SimpleNamespace(
        stdout=b"A partly readable result", stderr=b"Failed loading language 'ben'"))
    with pytest.raises(InputProblem, match="Install all selected"):
        list(batch_scrub.records(tmp_path / "generated.png", "eng+ben"))


@pytest.mark.parametrize("language", ["unknown", None, {}])
def test_invalid_replacement_language_fails_closed(language):
    case = CASES["en"]
    with pytest.raises(InputProblem):
        final_review.apply_edits(case["text"], [], [
            dict(text="Patient", action="area", start=0, language=language)], Scrubber(), [])


@pytest.mark.parametrize("field", ["病历号", "Numéro de dossier", "مریض نمبر", "রোগীর নম্বর", "Nomor rekam medis"])
def test_repeated_chart_conflict(field):
    with pytest.raises(InputProblem, match="Conflicting patient IDs"):
        inspect_record({"text": f"{field}: EX-1\n{field}: EX-2\nNo change after 24 hours."}, Scrubber())
