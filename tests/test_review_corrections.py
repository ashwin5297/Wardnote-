"""Synthetic hospital form and reviewer correction regression cases."""
import pytest

from src import ai
from src.scrubber import InputProblem, Scrubber
from src.surrogates import person_alias
from src.ui import revised_record


@pytest.mark.parametrize(("line", "expected"), [
    ("UHID No.: DEMO-42", "UHID No.: <UHID>"),
    ("MRN Number: DEMO/28.04-A", "MRN Number: <UHID>"),
    ("IPD No. : DEMO/28", "IPD No. : <UHID>"),
    ("Mobile No.: +91 998-811-1122", "Mobile No.: <PHONE>"),
    ("Patient’s name: Example Patient", "Patient’s name: <PERSON>"),
    ("मरीज का नाम: कल्पित व्यक्ति", "मरीज का नाम: <PERSON>"),
    ("रुग्णाचे नाव: काल्पनिक नाव", "रुग्णाचे नाव: <PERSON>"),
    ("நோயாளியின் பெயர்: மாதிரி பெயர்", "நோயாளியின் பெயர்: <PERSON>"),
    ("पत्ता: काल्पनिक नगर", "पत्ता: <ADDRESS>"),
    ("முகவரி: மாதிரி தெரு", "முகவரி: <ADDRESS>"),
    ("Father’s name: example relative", "Father’s name: <PERSON>"),
    ("D/O example relative", "D/O <PERSON>"),
    ("S/O: example relative", "S/O: <PERSON>"),
    ("पिता का नाम: कल्पित नाम", "पिता का नाम: <PERSON>"),
    ("தந்தையின் பெயர்: மாதிரி பெயர்", "தந்தையின் பெயர்: <PERSON>"),
])
def test_form_labels(line, expected):
    assert Scrubber().scrub(line)[0] == expected


def test_relative_keeps_independent_alias_and_preserves_clinical_content():
    key = bytes(range(32))
    note = ("Name: Demo Patient\nUHID No.: DEMO-42\nMother’s name: Demo Relative\n"
            "Demo Relative accompanied Demo Patient.\nC/O fatigue.\nMother reports no fever.")
    clean, _ = Scrubber(key=key, surrogate=True).scrub(note)
    assert clean.count(person_alias(key, "Demo Patient", "DEMO-42")) == 2
    assert clean.count(person_alias(key, "Demo Relative")) == 2
    assert "C/O fatigue.\nMother reports no fever." in clean


def test_manual_rule_overlaps_automatic_and_masks_literal_case_variants():
    payload = {"text": "Navi Mumbai/ward(β) provided a clinical review. Repeat at NAVI MUMBAI/WARD(Β).",
               "manual_terms": ["Mumbai/ward(β)"]}
    row = revised_record(payload, Scrubber(["Navi Mumbai"]))
    assert row["clean"].count("<PRIVATE>") == 2
    assert row["candidate"]["conversations"][1]["content"] == row["clean"]
    assert "".join(a + b for a, b, _ in row["parts"]) + row["tail"] == payload["text"]


def test_overlapping_occurrences_hide_the_entire_sequence():
    args = {"text": "Document barcode ABABA on form", "manual_terms": ["aba"]}
    assert revised_record(args, Scrubber())["clean"] == "Document barcode <PRIVATE> on form"
    assert ai.check(args["text"], [["MANUAL", "ABA"]], Scrubber(), b"test")["suggested"] == "Document barcode <PRIVATE> on form"


def test_undo_and_quality_filter():
    payload = {"text": "Routine observation continued at the example research centre.", "manual_terms": []}
    initial = revised_record(payload, Scrubber())
    assert initial["candidate"]
    masked = revised_record({**payload, "manual_terms": ["observation continued at the example research centre"]}, Scrubber())
    assert masked["issue"] == "short" and masked["candidate"] is None
    assert revised_record(payload, Scrubber()) == initial


def test_manual_literal_is_rechecked_inside_ai_edit():
    result = ai.check("Repeat observation at centre(β)west.", [["MANUAL", "centre(β)"]], Scrubber(), b"test")
    assert "preview" not in result
    assert result["suggested"] == "Repeat observation at <PRIVATE>west."


@pytest.mark.parametrize("terms", [None, [" "], [4], ["x"] * 101])
def test_invalid_manual_rules(terms):
    with pytest.raises(InputProblem):
        revised_record({"text": "text", "manual_terms": terms}, Scrubber())
