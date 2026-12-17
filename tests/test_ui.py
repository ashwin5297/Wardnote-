"""Regression checks for the local review interface and its export candidates."""
import http.client
import json
import threading

import pytest

from src.scrubber import InputProblem, Scrubber
from src.ui import ReviewServer, extract


def test_import_uses_row_identity_and_keeps_source_separate():
    note = "🩺 Fiction Person attended outpatient review on 04/03/2025. Symptoms improved at follow-up."
    payload = json.dumps({"text": note, "patient_name": "Fiction Person", "ignored": "PRIVATE_COLUMN"})
    row, = extract(payload.encode(), ".jsonl", Scrubber(), "eng")
    source = "".join(pre + value for pre, value, kind in row["parts"]) + row["tail"]
    assert source == note
    assert row["clean"] == note.replace("Fiction Person", "<PERSON>").replace("04/03/2025", "<DATE>")
    assert row["candidate"]["text"] == row["clean"]
    assert "PRIVATE_COLUMN" not in json.dumps(row)
    assert not row["flags"] and row["counts"]["DATE"] == 1


def test_ineligible_record_can_be_inspected_without_export():
    row, = extract(b"brief text", ".txt", Scrubber(), "eng")
    assert row["issue"] == "short" and row["candidate"] is None
    # A lowercase pair can be highlighted as a possible name. The private
    # source view must still show the entire original in either case.
    assert "".join(a + b for a, b, _ in row["parts"]) + row["tail"] == "brief text"
    with pytest.raises(InputProblem):
        extract(b"[]", ".jsonl", Scrubber(), "eng")


def test_local_request_and_assets():
    with ReviewServer(0, Scrubber(), "eng") as server:
        thread = threading.Thread(target=server.serve_forever)
        thread.start()
        try:
            conn = http.client.HTTPConnection(*server.server_address, timeout=5)
            conn.request("GET", "/")
            page = conn.getresponse()
            assert page.status == 200 and page.getheader("Cache-Control") == "no-store"
            assert b"Document review" in page.read()
            for asset in ["/workspace.js", "/style.css", "/fonts/instrument-serif-400.ttf"]:
                conn.request("GET", asset)
                response = conn.getresponse()
                assert response.status == 200 and response.read()

            conn.request("POST", "/api/extract/txt", b"Test note", {"X-Wardnote-Request": "review"})
            response = conn.getresponse()
            assert response.status == 200 and json.load(response)["rows"][0]["issue"] == "short"
            conn.request("POST", "/api/extract/txt", b"Test note",
                         {"X-Wardnote-Request": "review", "Origin": "https://unrelated.example"})
            response = conn.getresponse()
            assert response.status == 403
            response.read()
            conn.close()
        finally:
            server.shutdown()
            thread.join(timeout=5)
