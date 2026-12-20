import base64
from contextlib import contextmanager
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from threading import Thread

import pytest

from src import hims
from src.fhir_client import FhirClient
from src.scrubber import InputProblem, Scrubber
from src.ui import ReviewServer, extract

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


@contextmanager
def serving(server):
    with server:
        worker = Thread(target=server.serve_forever)
        worker.start()
        try:
            yield server
        finally:
            server.shutdown()
            worker.join()


def request(server, method, path, body=None, headers=None):
    conn = HTTPConnection(*server.server_address, timeout=5)
    try:
        conn.request(method, path, body, {"X-Wardnote-Request": "review", **(headers or {})})
        res = conn.getresponse()
        return res.status, json.load(res)
    finally:
        conn.close()


def metadata(*types):
    return {"resourceType": "CapabilityStatement", "fhirVersion": "4.0.1", "rest": [
        {"mode": "server", "resource": [{"type": name, "interaction": [{"code": "read"}]} for name in types]}
    ]}


@contextmanager
def hospital(routes):
    trace = []
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            trace.append((self.command, self.path))
            status, mime, content = routes[self.path]
            self.send_response(status)
            self.send_header("Content-Type", mime)
            self.end_headers()
            self.wfile.write(content if isinstance(content, bytes) else json.dumps(content).encode())

    with serving(ThreadingHTTPServer(("127.0.0.1", 0), Handler)) as server:
        yield FhirClient(f"http://127.0.0.1:{server.server_port}/r4"), trace


def document(attachment):
    return {"resourceType": "DocumentReference", "id": "doc-1", "status": "current",
            "subject": {"display": "Example Person"}, "content": [{"attachment": attachment}]}


def test_regional_imports_and_minimized_csv():
    with serving(ReviewServer(0, Scrubber(), "eng")) as server:
        code, catalog = request(server, "GET", "/api/hims/options")
        assert code == 200 and not catalog["configured"]
        assert len(catalog["regions"]) == 8
        for region in catalog["regions"]:
            assert "other" in region["systems"] and set(region["systems"]) <= catalog["systems"].keys()
        csv = (EXAMPLES / "synthetic-hims.csv").read_bytes()
        code, result = request(server, "POST", "/api/hims/columns", csv)
        assert code == 200 and result["columns"] == ["chart_no", "patient", "progress_note", "administrative_field"]
        code, result = request(server, "POST", "/api/hims/csv", csv, {
            "X-Wardnote-Columns": '{"text":2,"patient_name":1,"patient_id":0}'})
        assert code == 200 and "PRIVATE_DEMO_COLUMN" not in json.dumps(result)
        row, = result["rows"]
        assert "Demo Patient" not in row["clean"] and "<PERSON>" in row["clean"]
        assert request(server, "POST", "/api/hims/csv", csv, {"X-Wardnote-Columns": '{"text":1,"patient_id":1}'})[0] == 422
        assert request(server, "POST", "/api/hims/check", "{}")[0] == 409
        assert request(server, "POST", "/api/hims/read", "{}", {"Origin": "https://demo.invalid"})[0] == 403


@pytest.mark.parametrize("csv", ["same,same\na,b", "col,\na,b", "col,extra\na", "col\na,b"])
def test_malformed_csv(csv):
    with pytest.raises(InputProblem):
        list(hims.csv_rows(csv, {"text": "col"}))


def test_abdm_style_document_and_reference_sections():
    source = (EXAMPLES / "synthetic-document.json").read_bytes()
    reviewed, = extract(source, ".json", Scrubber(), "eng")
    assert "<PERSON> attended" in reviewed["clean"] and "Synthetic author" not in json.dumps(reviewed)
    bundle = json.loads(source)
    section = bundle["entry"][0]["resource"]["section"][0]
    section.clear()
    section["entry"] = [{"reference": "Observation/ob1"}]
    obs = {"resourceType": "Observation", "id": "ob1", "subject": {"reference": "Patient/demo-patient"},
           "valueString": "Demo Patient returned for follow up."}
    bundle["entry"].append({"resource": obs})
    assert hims.fhir_row(bundle)["text"] == obs["valueString"]
    obs["subject"]["reference"] = "Patient/else"
    with pytest.raises(InputProblem):
        hims.fhir_row(bundle)
    bundle["entry"].append({"resource": {"resourceType": "Patient"}})
    with pytest.raises(InputProblem):
        hims.fhir_row(bundle)


FHIR = "application/fhir+json"
NOTE = b"Example Person has improved exercise tolerance since admission. Continue routine monitoring."


@pytest.mark.parametrize("binary_type", ["text/plain", FHIR])
def test_live_read_from_review_through_binary(binary_type):
    body = NOTE if binary_type == "text/plain" else {"resourceType": "Binary", "id": "b1", "contentType": "text/plain",
                                                      "data": base64.b64encode(NOTE).decode()}
    routes = {"/r4/metadata": (200, FHIR, metadata("DocumentReference", "Binary", "Patient")),
              "/r4/DocumentReference/doc-1": (200, FHIR, document({"contentType": "text/plain", "url": "Binary/b1"})),
              "/r4/Binary/b1": (200, binary_type, body)}
    with hospital(routes) as (client, trace), serving(ReviewServer(0, Scrubber(), "eng", fhir=client)) as server:
        assert request(server, "POST", "/api/hims/check", "{}") == (200, {"types": ["DocumentReference"]})
        code, result = request(server, "POST", "/api/hims/read", '{"id":"doc-1","type":"DocumentReference"}')
        assert code == 200
        row, = result["rows"]
        assert row["candidate"]["text"] == NOTE.decode().replace("Example Person", "<PERSON>")
        assert trace == [("GET", "/r4/" + p) for p in ("metadata", "metadata", "DocumentReference/doc-1", "Binary/b1")]


@pytest.mark.parametrize("target", ["https://other.invalid/Binary/b", "../Binary/b", "Binary/b?q=1", "Binary/..",
                                    "Binary/a%2Fb", "https://site.invalid/other/Binary/b"])
def test_rejects_external_or_ambiguous_attachments(target):
    client = FhirClient("https://site.invalid/r4", "synthetic-token")
    with pytest.raises(InputProblem):
        client.binary(target, "text/plain")


@pytest.mark.parametrize("url, token", [("http://example.org", None), ("http://127.0.0.1", "test"),
                                        ("https://token@example.org/r4", None), ("https://example.org/?key=q", None)])
def test_connection_configuration(url, token):
    with pytest.raises(InputProblem):
        FhirClient(url, token)


def test_rejects_bad_capability_redirect_and_wrong_resource():
    cap = metadata("Observation")
    routes = {"/r4/metadata": (200, FHIR, cap), "/r4/Observation/a": (302, "text/plain", b"SECRET")}
    with hospital(routes) as (client, trace):
        for resource, rid in [("Patient", "a"), ("Observation", ".."), ("Observation", "a/b")]:
            with pytest.raises(InputProblem):
                client.read(resource, rid)
        assert not trace
        with pytest.raises(InputProblem, match="HTTP 302"):
            client.read("Observation", "a")
        routes["/r4/Observation/a"] = (200, FHIR, {"resourceType": "Observation", "id": "b"})
        with pytest.raises(InputProblem, match="match"):
            client.read("Observation", "a")
        cap["fhirVersion"] = "5.0.0"
        with pytest.raises(InputProblem, match="R4"):
            client.read("Observation", "a")
        assert {p for _, p in trace} == {"/r4/metadata", "/r4/Observation/a"}


def test_narrative_markup_and_unsupported_file_links():
    html = b"<html><head><title>Hidden name</title></head><body><p>Clinical note</p><script>private</script></body></html>"
    assert hims.fhir_row(document({"contentType": "text/html", "data": base64.b64encode(html).decode()}))["text"] == "Clinical note"
    with pytest.raises(InputProblem):
        hims.fhir_row(document({"contentType": "text/plain", "url": "Binary/b1"}))
    with pytest.raises(InputProblem):
        hims.fhir_row({"resourceType": "Bundle", "type": "searchset"})


@pytest.mark.parametrize("source, secret", [("NHS number: 943 000 0000", "943"), ("CPF: 111.222.333-00", "222"),
                                            ("Emirates ID: 000-0000-0000000-0", "000"), ("NHI: TEST123", "TEST"),
                                            ("患者姓名：合成姓名", "合成姓名"), ("اسم المريض: تجريبي", "تجريبي")])
def test_form_labels(source, secret):
    clean, hits = Scrubber().scrub(source)
    assert secret not in clean and hits


def test_hospital_browser_live_import():
    import shutil
    playwright = pytest.importorskip("playwright.sync_api")
    routes = {"/r4/metadata": (200, FHIR, metadata("Observation")),
              "/r4/Observation/demo": (200, FHIR, {"resourceType": "Observation", "id": "demo", "status": "final",
                                                   "subject": {"display": "Example Person"}, "valueString": NOTE.decode()})}
    with playwright.sync_playwright() as runtime:
        exe = shutil.which("chromium") or runtime.chromium.executable_path
        if not Path(exe).is_file():
            pytest.skip("Install Chromium for the hospital browser test.")
        browser = runtime.chromium.launch(executable_path=exe)
        try:
            with hospital(routes) as (client, trace), serving(ReviewServer(0, Scrubber(), "eng", fhir=client)) as server:
                page = browser.new_page()
                page.goto(f"http://127.0.0.1:{server.server_port}")
                page.get_by_role("button", name="Import documents", exact=True).click()
                page.locator("#hospital-open").click()
                page.locator("#hospital-region").select_option("afro")
                assert page.locator("#hospital-method").input_value() == "live"
                page.locator("#hospital-check").click()
                playwright.expect(page.locator("#hospital-type")).to_have_value("Observation")
                page.locator("#hospital-id").fill("demo")
                page.locator("#hospital-import").click()
                playwright.expect(page.locator("#note")).to_contain_text("<PERSON> has improved")
                playwright.expect(page.locator("#export")).to_be_disabled()
                assert trace == [("GET", "/r4/metadata"), ("GET", "/r4/metadata"), ("GET", "/r4/Observation/demo")]
        finally:
            browser.close()


def test_bundled_binary_and_malformed_reference():
    bundle = json.loads((EXAMPLES / "synthetic-document.json").read_text())
    comp = bundle["entry"][0]["resource"]
    comp["section"] = [{"entry": [{"reference": "DocumentReference/doc-1"}]}]
    attachment = document({"contentType": "text/plain", "url": "Binary/demo"})
    attachment["subject"] = comp["subject"]
    bundle["entry"].extend([{"resource": attachment}, {"resource": {
        "resourceType": "Binary", "id": "demo", "contentType": "text/plain", "data": base64.b64encode(NOTE).decode()}}])
    assert hims.fhir_row(bundle)["text"] == NOTE.decode()
    del bundle["entry"][-1]
    with pytest.raises(InputProblem):
        hims.fhir_row(bundle)
    bundle["entry"][1]["fullUrl"] = {}
    with pytest.raises(InputProblem):
        hims.fhir_row(bundle)


def test_https_scoped_token_only_on_configured_base(monkeypatch):
    from unittest.mock import Mock
    reply = Mock(status=200)
    reply.getheader.side_effect = lambda key, default: FHIR if key == "Content-Type" else default
    reply.read.side_effect = [
        json.dumps(metadata("DocumentReference", "Binary")).encode(),
        json.dumps(document({"contentType": "text/plain", "url": "https://ehr.example/r4/Binary/b1"})).encode(),
        json.dumps({"resourceType": "Binary", "id": "b1", "contentType": "text/plain",
                    "data": base64.b64encode(NOTE).decode()}).encode(),
    ]
    conn = Mock()
    conn.getresponse.return_value = reply
    https = Mock(return_value=conn)
    monkeypatch.setattr("src.fhir_client.http.client.HTTPSConnection", https)
    client = FhirClient("https://ehr.example/r4", "synthetic-credential")
    with serving(ReviewServer(0, Scrubber(), "eng", fhir=client)) as server:
        assert "synthetic-credential" not in json.dumps(request(server, "GET", "/api/hims/options"))
        status, data = request(server, "POST", "/api/hims/read", '{"id":"doc-1","type":"DocumentReference"}')
        assert status == 200 and "synthetic-credential" not in json.dumps(data)
    assert [call.args for call in conn.request.call_args_list] == [
        ("GET", "/r4/metadata"), ("GET", "/r4/DocumentReference/doc-1"), ("GET", "/r4/Binary/b1")]
    assert all(call.args[0] == "ehr.example" for call in https.call_args_list)
    assert all(call.kwargs["headers"]["Authorization"] == "Bearer synthetic-credential"
               for call in conn.request.call_args_list)


def search_routes(param="patient"):
    cap = metadata("DiagnosticReport", "DocumentReference")
    report_capability = cap["rest"][0]["resource"][0]
    report_capability["interaction"].append({"code": "search-type"})
    report_capability["searchParam"] = [{"name": param, "type": "reference"}]
    report = {"resourceType": "DiagnosticReport", "id": "report-1", "status": "final",
              "subject": {"reference": "Patient/pt-demo", "display": "Example Person"},
              "issued": "2025-02-03T12:30:00Z", "conclusion": NOTE.decode()}
    result = {"resourceType": "Bundle", "type": "searchset", "entry": [{"resource": dict(report)}],
              "link": [{"relation": "next", "url": "https://unrelated.invalid/secret"}]}
    query = "/r4/DiagnosticReport?" + param + "=Patient%2Fpt-demo&_count=20&_elements=id%2Csubject%2Cstatus%2Cissued"
    return {"/r4/metadata": (200, FHIR, cap), query: (200, FHIR, result),
            "/r4/DiagnosticReport/report-1": (200, FHIR, report)}


@pytest.mark.parametrize("param", ["patient", "subject"])
def test_search_minimizes_clinical_data_and_rechecks_subject(param):
    routes = search_routes(param)
    with hospital(routes) as (client, trace), serving(ReviewServer(0, Scrubber(), "eng", fhir=client)) as server:
        assert request(server, "POST", "/api/hims/check", "{}")[1]["searchable"] == ["DiagnosticReport"]
        data = {"type": "DiagnosticReport", "patient": "pt-demo"}
        assert request(server, "POST", "/api/hims/search", json.dumps(data)) == (
            200, {"results": [{"id": "report-1", "date": "2025-02-03"}], "more": True})
        assert len(trace) == 3
        routes["/r4/DiagnosticReport/report-1"][2]["subject"] = {"reference": "Patient/other"}
        code, error = request(server, "POST", "/api/hims/read", json.dumps({**data, "id": "report-1"}))
        assert code == 422 and "rows" not in error and "pt-demo" not in error["error"]
        assert all(path.startswith("/r4/") for _, path in trace)


def test_search_never_runs_without_one_valid_patient_and_advertised_param():
    routes = search_routes()
    with hospital(routes) as (client, trace):
        for invalid in (None, "", "../Patient", "id&another=1", "a,b", "x" * 65):
            with pytest.raises(InputProblem):
                client.search("DiagnosticReport", invalid)
        assert not trace
        with pytest.raises(InputProblem):
            client.search("DocumentReference", "pt-demo")
        assert trace == [("GET", "/r4/metadata")]
        search = next(body for key, (_, _, body) in routes.items() if "?" in key)
        first = search["entry"][0]["resource"]
        search["entry"].append({"resource": {**first, "id": "next", "subject": {"reference": "Patient/other"}}})
        with pytest.raises(InputProblem, match="verify"):
            client.search("DiagnosticReport", "pt-demo")


def test_diagnostic_report_uses_issued_form_and_rejects_unsupported_attachments():
    report = {"resourceType": "DiagnosticReport", "conclusion": "A summary only.",
              "presentedForm": [{"contentType": "text/plain", "data": base64.b64encode(NOTE).decode()}]}
    assert hims.fhir_row(report)["text"] == NOTE.decode()
    report["presentedForm"][0]["contentType"] = "image/jpeg"
    with pytest.raises(InputProblem):
        hims.fhir_row(report)


def test_browser_patient_lookup_and_hl7_import():
    import shutil
    playwright = pytest.importorskip("playwright.sync_api")
    with playwright.sync_playwright() as runtime:
        exe = shutil.which("chromium") or runtime.chromium.executable_path
        if not Path(exe).is_file():
            pytest.skip("Install Chromium for the hospital browser test.")
        browser = runtime.chromium.launch(executable_path=exe)
        try:
            with hospital(search_routes()) as (client, trace), serving(ReviewServer(0, Scrubber(), "eng", fhir=client, allowed_chat=["Claude"])) as server:
                page = browser.new_page(viewport={"width": 390, "height": 844})
                expect = playwright.expect
                page.goto(f"http://127.0.0.1:{server.server_port}")
                page.set_default_timeout(5000)
                page.get_by_role("button", name="Import documents", exact=True).click()
                page.locator("#hospital-open").click()
                page.locator("#hospital-method").select_option("live")
                page.locator("#hospital-check").click()
                page.locator("#hospital-type").select_option("DiagnosticReport")
                page.locator("#hospital-find").select_option("patient")
                page.locator("#hospital-patient").fill("pt-demo")
                page.locator("#hospital-search").click()
                page.locator("#hospital-result").select_option("report-1")
                expect(page.locator("#hospital-import")).to_be_enabled()
                page.locator("#hospital-patient").fill("pt-change")
                expect(page.locator("#hospital-import")).to_be_disabled()
                expect(page.locator("#hospital-result")).to_be_hidden()
                page.locator("#hospital-patient").fill("pt-demo")
                page.locator("#hospital-search").click()
                page.locator("#hospital-result").select_option("report-1")
                page.locator("#hospital-import").click()
                expect(page.locator("#note")).to_contain_text("<PERSON> has improved")
                expect(page.locator("#export")).to_be_disabled()
                count = len(trace)
                page.get_by_role("button", name="Import documents", exact=True).click()
                page.locator("#hospital-open").click()
                page.locator("#hospital-method").select_option("hl7")
                page.locator("#hospital-file").set_input_files(str(EXAMPLES / "synthetic.hl7"))
                page.locator("#hospital-import").click()
                expect(page.locator("#note")).to_contain_text("<PERSON> returned")
                page.locator("#approve").click()
                page.locator("#compared").check()
                page.locator("#authorized-reviewer").check()
                playwright.expect(page.locator("#compare-confirm")).to_be_disabled()
                checks = page.locator("#risk-checks input")
                assert checks.count() == 4
                for box in checks.all():
                    box.check()
                page.locator("#compare-confirm").click()
                page.locator("#ai-open").click()
                page.locator("#ai-passages label").filter(has_text="fluids").click()
                page.locator("#ai-check").click()
                expect(page.locator("#ai-share")).to_be_visible()
                preview = page.locator("#ai-preview").input_value()
                assert "Noma" not in preview and "CHART" not in preview and "fluids" in preview
                assert len(trace) == count
        finally:
            browser.close()
