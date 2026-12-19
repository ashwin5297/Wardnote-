import hashlib
import hmac
import json
import socket
import subprocess
import sys
from datetime import date
from pathlib import Path

import pymupdf
import pytest
from faker import Faker

import batch_scrub
from app import review
from src.audit import Audit
from src.export_medgemma import quality_issue
from src.scrubber import Match, Scrubber, load_blocklist, DEFAULT_BLOCKLIST, local_analyzer
from src.surrogates import person_alias, shift_dates

ROOT = Path(__file__).resolve().parents[1]
KEY = bytes(range(32))


def test_name_seed_and_patient_mapping():
    fake = Faker("en_IN")
    fake.seed_instance(int.from_bytes(hmac.digest(KEY, b"test person", hashlib.sha256), "big"))
    assert person_alias(KEY, "TEST Person") == fake.name()
    scrub = Scrubber(key=KEY, surrogate=True, shift=True)
    alias = person_alias(KEY, "One Example", "P-0001")
    for original in ("One Example", "Example One"):
        clean, _ = scrub.scrub(f"Name: {original}\n{original} visited on 2024-02-29.", "P-0001")
        assert clean.count(alias) == 2 and original not in clean
        assert shift_dates(KEY, "P-0001", "2024-02-29") in clean
    assert person_alias(b"x"*32, "One Example") != person_alias(KEY, "One Example")


def test_interval_and_fallback():
    a, b = (date.fromisoformat(shift_dates(KEY, "P1", day)) for day in ("2024-02-28", "2024-03-02"))
    assert a != date(2024, 2, 28) and (b-a).days == 3
    assert shift_dates(KEY, "", "2024-03-02") == "<DATE>"
    assert shift_dates(KEY, "P1", "31/02/2024") == "<DATE>"
    with pytest.raises(ValueError):
        Scrubber(key=b"short", shift=True)
    with pytest.raises(ValueError):
        Scrubber(key=KEY, shift=True).scrub("UHID: AAA\nUHID: BBB")


def test_tags_and_indian_identifiers():
    text = ("Patient: काल्पनिक नाम\nUHID: DEMO-77\nABHA 11-2222-3333-4444\n"
            "Aadhaar 0000 1111 2222\n+91 99999 00001\nABCPA0000Z\n"
            "demo@invalid.test\nPanvel\nपनवेल\n12/03/2025\nAddress: Private Road")
    clean, hits = Scrubber(load_blocklist(DEFAULT_BLOCKLIST)).scrub(text)
    assert {m.kind for m in hits} >= {"PERSON", "UHID", "ABHA", "AADHAAR", "PHONE", "PAN", "CONTACT", "LOCATION", "DATE", "ADDRESS"}
    assert all(text[m.start:m.end] not in clean for m in hits)
    assert clean.count("<LOCATION>") == 2


def test_audit_masks_undetected_context(tmp_path):
    raw = "Visited Panvel SecretWord 411111 OtherSecret"
    i = raw.index("411111")
    a = Audit()
    for score in (.39, .4, .65, .66):
        a.record(3, raw, [Match(i, i+6, "PIN", score)])
    p = tmp_path/"report"
    a.write(p)
    report = json.loads(p.read_text())
    assert report["entity_counts"]["PIN"] == 4
    assert [x["score"] for x in report["low_confidence"]] == [.4, .65]
    for sensitive in ("SecretWord", "OtherSecret", "411111", "Panvel"):
        assert sensitive.lower() not in p.read_text().lower()


@pytest.mark.parametrize("s,reason", [
    ("", "short"), ("a"*49, "short"), ("."*60, "ocr_noise"), ("a"*50, None),
    ("a"*70+"�"*30, None), ("a"*69+"�"*31, "ocr_noise"),
    ("रोगी की स्थिति स्थिर है। "*8, None),
])
def test_quality(s, reason):
    assert quality_issue(s) == reason


def test_batch_cli_and_review(tmp_path):
    inp = tmp_path/"input.csv"
    inp.write_text('patient_id,patient_name,text,private_column\n'
                   'DEMO,Fiction Person,Fiction Person came on 01/03/2025 for scheduled outpatient review of symptoms.,DO_NOT_EXPORT\n'
                   'DEMO,Fiction Person,tiny,DO_NOT_EXPORT\n')
    key = tmp_path/"key"
    key.write_bytes(KEY)
    out = tmp_path/"batch"
    cmd = [sys.executable, str(ROOT/"app.py"), "prepare", str(inp), str(out),
           "--surrogates", "--shift-dates", "--key-file", str(key)]
    subprocess.run(cmd, check=True)
    assert subprocess.run(cmd, capture_output=True).returncode != 0
    audit = json.loads((out/"deid_audit_report.json").read_text())
    assert audit["rows"] == {"seen": 2, "candidates": 1, "skipped_short": 1}
    dst = tmp_path/"train.jsonl"
    subprocess.run([sys.executable, str(ROOT/"app.py"), "review", str(out), str(dst), "--source", str(inp)],
                   input="COMPARED\nAPPROVE\n", text=True, check=True)
    staged = json.loads((out/"candidates.jsonl").read_bytes())
    assert staged == {"status": "unreviewed", "text": json.loads(dst.read_bytes())["conversations"][1]["content"]}
    sample = json.loads(dst.read_text())
    assert [m["role"] for m in sample["conversations"]] == ["user", "assistant"]
    assert all(t not in dst.read_text() for t in ["Fiction Person", "DEMO", "DO_NOT_EXPORT", "01/03/2025"])


def test_incomplete_batch_rolls_back(tmp_path):
    inp = tmp_path/"input.jsonl"
    inp.write_text('{"text":"' + "a"*70 + '"}\n{')
    out = tmp_path/"out"
    with pytest.raises(SystemExit):
        batch_scrub.main([str(inp), str(out)])
    assert not out.exists()


def test_pdf_permanent_and_visible(tmp_path):
    inp = tmp_path/"private-name.pdf"
    with pymupdf.open() as doc:
        page = doc.new_page()
        page.insert_text((60, 60), "Name: Fiction Person")
        page.insert_text((60, 90), "Breathing improved during observation. Follow up in outpatient clinic.")
        rect = page.search_for("Fiction Person")[0]
        clinical = page.search_for("Breathing improved")[0]
        doc.set_metadata({"author": "PRIVATE_AUTHOR"})
        doc.embfile_add("private", b"SECRET_ATTACHMENT")
        doc.save(inp)
    out = tmp_path/"out"
    batch_scrub.main([str(inp), str(out), "--redact-pdf"])
    result = out / "unreviewed-pdfs/UNREVIEWED-000001.pdf"
    with pymupdf.open(result) as doc:
        assert not doc.embfile_names() and not doc.metadata["author"]
        assert not doc[0].search_for("Fiction Person")
        # The image itself must contain a black bar at the original glyphs.
        pix = doc[0].get_pixmap(clip=rect + (2, 2, -2, -2), colorspace=pymupdf.csGRAY)
        assert max(pix.samples) < 20
        kept = doc[0].get_pixmap(clip=clinical, colorspace=pymupdf.csGRAY)
        assert min(kept.samples) < 100 and max(kept.samples) == 255
    assert "Fiction Person" not in next(out.glob("*.txt")).read_text()


def test_image_pdf_refused(tmp_path):
    inp = tmp_path/"input.pdf"
    with pymupdf.open() as doc:
        page = doc.new_page()
        page.draw_rect((20, 20, 40, 40))
        doc.save(inp)
    with pytest.raises(SystemExit):
        batch_scrub.main([str(inp), str(tmp_path/"out"), "--redact-pdf"])
    assert not (tmp_path/"out").exists()


def test_local_presidio_and_blocklist_offline(monkeypatch, tmp_path):
    spacy = pytest.importorskip("spacy")
    pytest.importorskip("presidio_analyzer")
    model = spacy.blank("en")
    model.add_pipe("entity_ruler").add_patterns([{"label": "PERSON", "pattern": "Fixture Name"}])
    model.to_disk(tmp_path/"model")
    def deny(*args):
        pytest.fail("attempted network access")
    monkeypatch.setattr(socket.socket, "connect", deny)
    analyzer = local_analyzer(str(tmp_path/"model"), ["Panvel"])
    clean, _ = Scrubber(analyzer=analyzer).scrub("Fixture Name visited Panvel.")
    assert clean == "<PERSON> visited <LOCATION>."


def test_name_only_date_key_and_skipped_review(tmp_path, monkeypatch):
    text, _ = Scrubber(key=KEY, shift=True).scrub("Name: Example One\nAdmission 2024-03-02")
    assert shift_dates(KEY, "Example One", "2024-03-02") in text
    batch_scrub.main([str(ROOT/"examples/synthetic.jsonl"), str(tmp_path/"batch")])
    monkeypatch.setattr("builtins.input", lambda _: "")
    reviewed = tmp_path/"reviewed"
    review(tmp_path/"batch", reviewed, source=ROOT/"examples/synthetic.jsonl")
    assert reviewed.read_bytes() == b""
    with pytest.raises(FileExistsError):
        review(tmp_path/"batch", reviewed, source=ROOT/"examples/synthetic.jsonl")
