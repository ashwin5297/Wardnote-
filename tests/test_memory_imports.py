"""Browser imports must never stage a source copy, even on an error."""
import http.client
import json
from pathlib import Path
import subprocess
import tempfile
import threading

import pymupdf
import pytest

from src.scrubber import InputProblem, Scrubber
from src.ui import ReviewServer, extract


EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
NOTE = "Continue metformin 500 mg daily. No adverse reactions. Review in 48 hours."


@pytest.fixture
def no_staging(monkeypatch):
    def fail(*args, **kwargs):
        pytest.fail("Attempted to stage an upload")
    for name in ("TemporaryDirectory", "NamedTemporaryFile", "TemporaryFile", "mkstemp", "mkdtemp"):
        monkeypatch.setattr(tempfile, name, fail)
    monkeypatch.setattr(Path, "write_bytes", fail)
    monkeypatch.setattr(Path, "write_text", fail)


@pytest.mark.parametrize("hospital_mode", [True, False])
def test_pdf_http_import_never_stages_source(no_staging, hospital_mode):
    with pymupdf.open() as doc:
        page = doc.new_page()
        page.insert_text((30, 60), "MRN: DEMO-8829\n" + NOTE)
        good = doc.tobytes()
        locked = doc.tobytes(encryption=pymupdf.PDF_ENCRYPT_AES_256,
                             owner_pw="synthetic-owner", user_pw="synthetic-user")
    with ReviewServer(0, Scrubber(), "eng", hospital_mode=hospital_mode) as server:
        worker = threading.Thread(target=server.serve_forever)
        worker.start()
        try:
            for data, expected in [(good, 200), (locked, 422), (b"broken DEMO-8829", 422)]:
                conn = http.client.HTTPConnection(*server.server_address, timeout=5)
                conn.request("POST", "/api/extract/pdf", data, {"X-Wardnote-Request": "review"})
                response = conn.getresponse()
                body = json.loads(response.read())
                conn.close()
                assert response.status == expected
                assert response.getheader("Cache-Control") == "no-store"
                if expected == 200:
                    row, = body["rows"]
                    assert row["status"] == "unreviewed" and "8829" not in row["clean"]
                    assert "<UHID>" in row["clean"] and NOTE in row["clean"]
                else:
                    assert "8829" not in body["error"]
        finally:
            server.shutdown()
            worker.join()


def test_structured_and_text_inputs_do_not_need_temp_files(no_staging):
    for suffix, data in [
        (".txt", NOTE.encode()),
        (".json", (EXAMPLES / "synthetic-document.json").read_bytes()),
        (".hl7", (EXAMPLES / "synthetic.hl7").read_bytes()),
        (".jsonl", json.dumps({"text": NOTE}).encode()),
        (".csv", ('\ufefftext,ignored\r\n"' + NOTE + '\r\nFollow up.",private\r\n').encode()),
    ]:
        rows = extract(data, suffix, Scrubber(), "eng")
        assert rows and all(r["status"] == "unreviewed" for r in rows)
        if suffix == ".csv":
            assert rows[0]["clean"] == NOTE + "\nFollow up."
    with pytest.raises(InputProblem):
        extract(b"{}", ".json", Scrubber(), "eng")


@pytest.mark.parametrize("suffix,header", [(".png", b"\x89PNG\r\n\x1a\n"), (".jpg", b"\xff\xd8\xff"),
                                            (".jpeg", b"\xff\xd8\xff")])
def test_ocr_uses_pipe_even_on_failure(tmp_path, monkeypatch, no_staging, suffix, header):
    payload = header + b"synthetic"
    calls = []

    def ocr(command, **options):
        assert command == ["tesseract", "stdin", "stdout", "-l", "hin+mar+eng"]
        assert options["input"] == payload
        calls.append(options)
        if len(calls) > 1:
            raise subprocess.TimeoutExpired(command, 180)
        return subprocess.CompletedProcess(command, 0, NOTE.encode(), b"")

    monkeypatch.setattr(subprocess, "run", ocr)
    row, = extract(payload, suffix, Scrubber(), "hin+mar+eng")
    assert row["clean"] == NOTE and calls[0]["env"] is None
    with pytest.raises(subprocess.TimeoutExpired):
        extract(payload, suffix, Scrubber(), "hin+mar+eng", private_dir=tmp_path)
    assert all(calls[1]["env"][k] == str(tmp_path.resolve()) for k in ("TMPDIR", "TEMP", "TMP"))
    with pytest.raises(InputProblem):
        extract(b"not an image", suffix, Scrubber(), "eng")
    assert len(calls) == 2 and not list(tmp_path.iterdir())
