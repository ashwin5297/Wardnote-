import http.client
import io
import json
import threading
from zipfile import ZipFile

import pytest

from src import ai, evidence, final_review
from src.scrubber import InputProblem, Scrubber
from src.ui import ReviewServer, inspect_record


def test_known_name_component_and_residual_check():
    source = {"text": "Fiction Example had fever. Fiction returned for review with stable symptoms.",
              "patient_name": "Fiction Example", "patient_id": "SECRET-42"}
    row = inspect_record(source, Scrubber())
    assert "Fiction" not in row["clean"] and "<PERSON> returned" in row["clean"]
    # Even after a reviewer retypes a first name, the provider preview stays blocked.
    note = row["clean"] + "\nFiction returned.\nGuardian: Other Relative\nCall +91 (998) 111 1122.\nVisit demo@example.invalid"
    out = ai.check(note, row["privacy_hints"], Scrubber(), b"local")
    assert out["findings"] and "ticket" not in out and "preview" not in out
    for private in ["Fiction", "Relative", "998", "demo@example.invalid"]:
        assert private not in out["suggested"]
    ok = ai.check(out["suggested"], row["privacy_hints"], Scrubber(), b"local")
    assert ok["findings"] == {} and ok["preview"] == ai.prompt(ok["note"])


def test_skill_zip_is_instruction_only():
    with ZipFile(io.BytesIO(ai.skill_archive())) as z:
        assert z.namelist() == ["wardnote-extract/SKILL.md"]
        content = z.read(z.namelist()[0]).decode()
        assert ai.INSTRUCTIONS in content
        assert content.startswith("---\nname: wardnote-extract")


@pytest.mark.parametrize("provider", ["OpenAI", "Anthropic"])
@pytest.mark.parametrize("profile", ["clinical", "pharma"])
def test_provider_boundary_and_exact_body(monkeypatch, provider, profile):
    sentences = "Fever improved. The patient continued oral fluids after the clinical review."
    answer = {k: [] for k in evidence.fields(profile)}
    answer["outcomes" if profile == "pharma" else "symptoms"] = ["Fever improved."]
    text = json.dumps(answer)
    observed = []
    class Connection:
        def __init__(self, host, timeout):
            self.host = host

        def request(self, method, path, data, headers):
            observed.append((self.host, path, json.loads(data)))

        def getresponse(self):
            response = io.BytesIO(json.dumps({
                "output": [{"type": "message", "content": [{"type": "output_text", "text": text}]}],
                "content": [{"type": "text", "text": text}],
            }).encode())
            response.status = 200
            return response

        def close(self):
            pass
    monkeypatch.setattr(http.client, "HTTPSConnection", Connection)
    server = ReviewServer(0, Scrubber(), "eng", {provider: ("synthetic-key", "fixture-model")},
                          allowed_chat=["Claude"])
    thread = threading.Thread(target=server.serve_forever)
    thread.start()
    def post(path, body):
        with_conn = http.client.HTTPConnection(*server.server_address, timeout=4)
        try:
            target = path if path.startswith("/") else "/api/ai/" + path
            with_conn.request("POST", target, json.dumps(body),
                              {"X-Wardnote-Request": "review"})
            resp = with_conn.getresponse()
            return resp.status, json.load(resp)
        finally:
            with_conn.close()
    try:
        # An arbitrary note or an unsigned record must never issue a sharing ticket.
        status, blocked = post("check", {"note": sentences + " Demo@private.invalid",
                                         "known": [], "profile": profile, "provider": provider})
        assert status == 422 and "preview" not in blocked
        status, data = post("/api/extract/jsonl", {"text": sentences, "patient_id": "Secret-42"})
        row, = data["rows"]
        assert row["status"] == "unreviewed" and "conversations" not in row["candidate"]
        receipt = {"inspection": row["inspection"], "note": row["clean"], "ranges": row["ranges"],
                   "known": row["privacy_hints"], "task": profile}
        compare = {**receipt, "source": sentences, "compared": True, "authorized": True}
        assert post("/api/review/compare", compare)[0] == 422
        compare["risk_checks"] = dict.fromkeys(final_review.CHECKS, True)
        for value in (False, "true", 1, None):
            checks = dict(compare["risk_checks"], places=value)
            assert post("/api/review/compare", {**compare, "risk_checks": checks})[0] == 422
        assert post("/api/review/compare", {**compare, "authorized": False})[0] == 422
        assert post("/api/review/compare", {**compare, "authorized": "true"})[0] == 422
        assert post("/api/review/compare", {**compare, "source": "changed"})[0] == 422
        assert post("/api/review/compare", {**compare, "compared": False})[0] == 422
        approved = post("/api/review/compare", compare)[1]
        request = {**receipt, **approved, "provider": provider, "profile": profile, "selected": [0]}
        for changes in ({"known": []}, {"note": "changed"}, {"ranges": [[0, 10]]}, {"task": "notes"},
                        {"approval": ""}, {"selected": []}, {"selected": [0, 1]}, {"selected": [False]},
                        {"selected": [-1]}, {"selected": [2]}, {"selected": ["Fever"]}):
            assert post("check", {**request, **changes})[0] == 422
        status, ok = post("check", request)
        assert observed == [] and status == 200
        assert ok["preview"] == ai.prompt("Fever improved.", profile)
        req = {"ticket": ok["ticket"], "profile": profile, "note": ok["note"], "provider": provider, "confirmed": True}
        other = "clinical" if profile == "pharma" else "pharma"
        assert post("send", {**req, "profile": other})[0] == 422
        assert post("send", {**req, "note": sentences + " Now changed."})[0] == 422
        assert post("send", {**req, "confirmed": False})[0] == 422
        assert post("send", {**req, "provider": "disabled"})[0] == 403
        assert post("validate", {**req, "reply": text, "provider": "Claude"})[0] == 422
        assert not observed
        assert post("send", {**req, "filename": "Private-person.pdf", "source": "PRIVATE_MARKER"}) == (200, answer)
        assert len(observed) == 1
        host, path, body = observed[0]
        if provider == "OpenAI":
            assert (host, path) == ("api.openai.com", "/v1/responses")
            assert body == {"input": ok["preview"], "model": "fixture-model", "store": False, "max_output_tokens": 4096}
        else:
            assert (host, path) == ("api.anthropic.com", "/v1/messages")
            assert body == {"messages": [{"role": "user", "content": ok["preview"]}], "model": "fixture-model", "max_tokens": 4096}
        for marker in ["PRIVATE_MARKER", "Private-person.pdf", "Secret-42", "synthetic-key", "oral fluids"]:
            assert marker not in str(body)
        assert post("validate", {**req, "reply": text}) == (200, answer)
        assert post("validate", {**req, "reply": text.replace("Fever improved.", "Invented condition")})[0] == 422
        assert len(observed) == 1
    finally:
        server.shutdown()
        thread.join(timeout=4)
        server.server_close()


def test_ticket_expiry(monkeypatch):
    monkeypatch.setattr(ai.time, "time", lambda: 50)
    checked = ai.check("The patient reported fatigue.", [], Scrubber(), b"secret")
    monkeypatch.setattr(ai.time, "time", lambda: 1851)
    with pytest.raises(InputProblem):
        ai.checked_note(checked, b"secret")
