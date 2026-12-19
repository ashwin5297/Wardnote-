"""Invented identity fields. Verify complete masking and clinical content separately."""
import json
from pathlib import Path

import pymupdf
import pytest

from src import ai, release
from src.pdf_redactor import redact_pdf
from src.scrubber import InputProblem, Scrubber, check_ocr_charts, matching_terms
from src.ui import inspect_record

TAIL = "\nContinue metformin 500 mg daily. No rash. Review after 48 hours. Change −2.5 mmol/L."


@pytest.mark.parametrize("field,secret,kind", [
    ("UHID", "DEMO–8829", "UHID"),
    ("MRN", "DEMO‑8829", "UHID"),
    ("MRN", "DEMO 8829", "UHID"),
    ("Hospital ID", "00\u00a011\u202f6699", "UHID"),
    ("Patient ID", "XX / 8829", "UHID"),
    ("Patient ID", "SYN-55\u200b42", "UHID"),
    ("Patient ID", "XX 128-043", "UHID"),
    ("Patient ID", "DEMO 804-XX", "UHID"),
    ("MRN", "DEMO 123A", "UHID"),
    ("Visit ID", "SYN 999$89", "UHID"),
    ("UHID", "JJ-08#8829", "UHID"),
    ("病历号", "EX－4998", "UHID"),
    ("رقم الملف الطبي", "تجريبي-٨٨٢٩", "UHID"),
    ("Nº de historia clínica", "DEMO–8829", "UHID"),
    ("রোগীর নম্বর", "ন-১৯৯৯", "UHID"),
    ("रोगी आईडी", "EX–०९९९", "UHID"),
    ("रोगी आईडी", "परीक्षण-२००१", "UHID"),
    ("রোগীর নম্বর", "পরীক্ষা-২০৩৫", "UHID"),
    ("UHID", "Z$test998", "UHID"),
    ("Hospital ID", "demo::85B", "UHID"),
    ("Specimen ID", "EX‑876", "UHID"),
    ("Visit ID", "EX 42 997", "UHID"),
    ("Phone", "0000‐001‐001", "PHONE"),
    ("电话", "0000－002－002", "PHONE"),
    ("ABHA", "00–1111–2222–3333", "ABHA"),
    ("Aadhaar", "0000‑0000‑0000", "AADHAAR"),
    ("الاسم", "شخصية وهمية", "PERSON"),
    ("住所", "虚构测试", "ADDRESS"),
])
def test_identifiers_have_no_suffix_and_keep_original_offsets(field, secret, kind):
    text = f"{field}: {secret}" + TAIL
    result = inspect_record({"text": text}, Scrubber())
    assert result["candidate"] and result["clean"] == f"{field}: <{kind}>" + TAIL
    assert "".join(a + b for a, b, _ in result["parts"]) + result["tail"] == text
    assert ai.check(text, [], Scrubber(), b"local")["findings"]


@pytest.mark.parametrize("value", ["#SYN-82", "[SYN-82]", "（SYN-82）", "\u200fSYN-82"])
def test_number_prefix_and_repetition_in_records(value):
    text = f"MRN: {value}\nRepeat SYN‑82." + TAIL
    result = inspect_record({"text": text}, Scrubber())
    assert result["clean"].count("<UHID>") == 2 and "82" not in result["clean"]
    assert result["candidate"] and TAIL in result["clean"]
    check_ocr_charts(text)


@pytest.mark.parametrize("value", ["[SYN-883", "（SYN-883", "SYN-883]", "SYN-883$29"])
def test_corrupt_ocr_token_still_stops_review(value):
    with pytest.raises(InputProblem, match="Unreadable chart") as error:
        check_ocr_charts("UHID: " + value + TAIL)
    assert "883" not in str(error.value)


@pytest.mark.parametrize("field,identity,clinical", [
    ("MRN", "DEMO-07", "500 mg"), ("UHID", "DEMO–07", "24 hours"),
    ("Phone", "0000000000", "500 mg"), ("Phone", "+91 00000 00000", "500 mg"),
    ("Teléfono", "000-000-0000", "500 mg"), ("الهاتف", "000-000-0000", "500 ملغ"),
    ("फोन", "0000000000", "500 मिलीग्राम"),
    ("MRN", "EX-401", "1.5 mg"), ("Phone", "0000000000", "1.5 mg"),
    ("MRN", "EX-401", "120/80 mmHg"), ("Phone", "0000000000", "120/80 mmHg"),
    ("MRN", "EX-401", "1,5 mg"), ("Phone", "0000000000", "1,5 mg"),
    ("MRN", "EX-401", "500mg"), ("Phone", "0000000000", "500mg"),
])
def test_ambiguous_numeric_suffix_requires_independent_decision(field, identity, clinical):
    record = {"text": f"{field}: {identity} {clinical}" + TAIL}
    scrubber = Scrubber()
    first = inspect_record(record, scrubber)
    assert first["blocked"] and not first["candidate"] and identity not in first["clean"]
    questions = first["questions"]
    expected = ["500", "500"] if clinical.startswith("500") else [clinical.split()[0]]
    assert [q["value"] for q in questions] == expected
    decisions = {q["id"]: "clinical" for q in questions}
    if len(questions) > 1:
        assert inspect_record(record, scrubber, decisions={questions[0]["id"]: "mask"})["blocked"]
    result = inspect_record(record, scrubber, decisions=decisions)
    assert result["candidate"] and identity not in result["clean"]
    assert result["clean"].endswith(clinical + TAIL)
    decisions[questions[0]["id"]] = "mask"
    masked = inspect_record(record, scrubber, decisions=decisions)
    assert masked["candidate"] and masked["clean"].endswith(TAIL)
    assert clinical not in masked["clean"][:-len(TAIL)]


@pytest.mark.parametrize("chart,repetition", [
    ("DEMO-417", "DEMO‑417"), ("DEMO-417", "DEMO – 417"), ("DEMO 417", "DEMO-417"),
    ("DEMO/417", "DEMO / 417"), ("DEMO – 417", "DEMO 417"),
])
def test_chart_variants_across_structured_import_and_ai(chart, repetition):
    text = f"Return visit for {repetition}." + TAIL
    known = [["UHID", chart]]
    assert matching_terms(text, known) == [("UHID", repetition)]
    assert "417" not in inspect_record({"text": text, "source_terms": known}, Scrubber())["clean"]
    row = {"text": f"MRN: {chart}\n{text}"}
    assert inspect_record(row, Scrubber())["clean"].count("<UHID>") == 2
    assert ai.check(text, known, Scrubber(), b"local")["findings"]


def test_chart_variants_for_aliases():
    scrubber = Scrubber(key=bytes(range(32)), surrogate=True, shift=True)
    subject = "Name: Example Mock\nMRN: DEMO-417 04/03/2021" + TAIL
    first, _ = scrubber.scrub(subject)
    second, _ = scrubber.scrub(subject.replace("-", "‑"))
    assert first == second and "04/03/2021" not in first and "<UHID> " in first


@pytest.mark.parametrize("sep", ["·", "–"])
def test_pdf_blackout_covers_both_spellings_and_preserves_dose(tmp_path, sep):
    source, output = tmp_path / "input.pdf", tmp_path / "output.pdf"
    font = Path(__file__).resolve().parents[1] / "src/web/fonts/dm-sans-400.ttf"
    text = (f"MRN: DEMO{sep}8829\nRepeat DEMO {sep} 8829.\n"
            "Continue metformin 500 mg daily. No reactions reported.")
    with pymupdf.open() as doc:
        page = doc.new_page()
        page.insert_text((50, 70), text, fontname="dmsans", fontfile=str(font), fontsize=12)
        doc.save(source)
    with pymupdf.open(source) as doc:
        digits = doc[0].search_for("8829")
        dose, = doc[0].search_for("500 mg")
        assert len(digits) == 2
    raw, clean, _ = redact_pdf(source, output, Scrubber())
    assert sep in raw and clean.count("<UHID>") == 2
    assert "8829" not in clean and "500 mg" in clean
    with pymupdf.open(output) as doc:
        page = doc[0]
        assert not page.get_text().strip()
        for rect in digits:
            assert max(page.get_pixmap(clip=rect + (2, 2, -2, -2)).samples) < 20
        pixels = page.get_pixmap(clip=dose).samples
        assert min(pixels) < 100 and max(pixels) > 230


def test_old_ungrouped_identifier_batches_cannot_be_released(tmp_path):
    (tmp_path / "deid_audit_report.json").write_text(json.dumps(
        dict(status="unreviewed", review_version=6, verified_rows=[])))
    with pytest.raises(InputProblem, match="predates"):
        release.read_manifest(tmp_path)
