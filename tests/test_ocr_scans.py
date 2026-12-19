"""Real Tesseract on fictional forms. Never download models from a test."""
from pathlib import Path
import shutil
import subprocess

import pytest

from src.scrubber import Scrubber
from src.ui import extract, inspect_record, revised_record


@pytest.mark.parametrize("label", ["नाव", "रुग्णाचे नाव"])
def test_marathi_name_does_not_hide_adjacent_dose(label):
    row = inspect_record({"text": f"{label}: काल्पनिक उदाहरण औषध: रोज 500 मिलिग्रॅम"}, Scrubber())
    assert row["clean"] == f"{label}: <PERSON> औषध: रोज 500 मिलिग्रॅम"


@pytest.mark.parametrize("file,language,negation,dose,follow_up", [
    ("hi", "hin", "उल्टी नहीं", "500 मिलीग्राम", "48 घंटे"),
    ("mr", "mar", "उलटी नाही", "500 मिलिग्रॅम", "48 तासांनी"),
    ("mixed", "hin+mar+eng", "उलटी नाही", "metformin 500 mg", "48 hours"),
])
def test_synthetic_local_scan(file, language, negation, dose, follow_up):
    if not shutil.which("tesseract"):
        pytest.skip("Local Tesseract required")
    packs = subprocess.check_output(["tesseract", "--list-langs"], text=True).splitlines()
    if not set(language.split("+")).issubset(packs):
        pytest.skip(f"Install {language} Tesseract data locally")
    image = Path(__file__).resolve().parents[1] / "examples" / f"synthetic-ocr-{file}.png"
    scrubber = Scrubber()
    row, = extract(image.read_bytes(), ".png", scrubber, language)
    raw = "".join(a + b for a, b, _ in row["parts"]) + row["tail"]
    assert "काल्पनिक उदाहरण" in raw and "<PERSON>" in row["clean"]
    # A short Devanagari phrase may be a name. Confirm only the exact known
    # clinical negation in these invented cases, never blanket-approve a row.
    assert row["blocked"] and [q["value"] for q in row["questions"]] == [negation]
    reviewed = revised_record({"text": raw, "manual_terms": [],
                               "decisions": {row["questions"][0]["id"]: "clinical"}}, scrubber)
    assert not reviewed["blocked"] and reviewed["candidate"]["status"] == "unreviewed"
    clean = reviewed["clean"]
    assert all(secret not in clean for secret in ("काल्पनिक", "उदाहरण", "SYN-", "8829"))
    assert all(term in clean for term in (negation, dose, follow_up))
    if file == "mixed":
        assert "SYN-8829" in raw and "<UHID>" in clean
