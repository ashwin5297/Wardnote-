"""Serve the private, single-laptop document review interface."""
import argparse
import csv
import json
import os
import re
import secrets
import subprocess
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from batch_scrub import EXTENSIONS, read_records
from .json_input import read_json
from .languages import LANGUAGES
from . import ai, evidence, final_review, hims, release
from .fhir_client import FhirClient
from .hims import MAX_BYTES, MAX_CHARS, MAX_ROWS
from .audit import Audit
from .export_medgemma import conversation, quality_issue, reviewed_output
from .scrubber import DEFAULT_BLOCKLIST, InputProblem, Scrubber, load_blocklist, local_analyzer

WEB = Path(__file__).with_name("web")
ASSETS = {"/" + p.relative_to(WEB).as_posix(): p for p in WEB.rglob("*") if p.is_file()}

# Synthetic fixtures are processed by the same detector as imported notes.
SAMPLES = {
    "Discharge summary.txt": """Patient name: Meera Patil
UHID: DEMO-2048
Admission: 04/03/2025
Facility: JJ Hospital

Clinical course
The patient presented with fever and fatigue for three days. The patient took paracetamol 500 mg orally for fever. No adverse reactions were reported. Symptoms improved during observation.

Outside report: the referring clinic sent a treatment summary.
Pending result: blood culture awaiting the final report.
Amended report: the laboratory issued a correction to the urine microscopy report.
Consult requested: outpatient respiratory review.
Precautions: confirm isolation instructions with the receiving team.

Discharge plan
Discharged on 07/03/2025 in stable condition. Follow up in the outpatient clinic in one week.""",
    "Outpatient follow-up.txt": """Patient name: Meera Patil
UHID: DEMO-2048
Review date: 14/03/2025

Assessment
The patient reports improved energy and normal oral intake since discharge. No further episodes of fever.

Follow-up
Continue routine outpatient review. The referral address includes Panvel, postal code 410206.""",
    "Referral letter.txt": """Patient name: Ravi Demo
UHID: DEMO-3012

Referral
The patient was referred from JJ Hospital for a routine specialist assessment on 06/03/2025. Please review the attached clinical history at the next outpatient visit.""",
}


def inspect_record(row, scrubber, *, manual_terms=(), decisions=None, edits=None):
    # Use the browser textarea line ending convention before collecting offsets.
    raw = row["text"].replace("\r\n", "\n").replace("\r", "\n")
    row = {**row, "text": raw}
    identity = [row.get(k, "") for k in ("patient_id", "patient_name")]
    review = release.evaluate(row, scrubber, manual_terms=manual_terms, decisions=decisions)
    clean, hits = review.clean, review.hits
    audit = Audit()
    audit.record(1, raw, hits)
    # Send source fragments instead of offsets. Browser strings and Python
    # index non-BMP Unicode differently.
    parts = []
    last = 0
    for hit in hits:
        parts.append([raw[last:hit.start], raw[hit.start:hit.end], hit.kind])
        last = hit.end
    edits = [] if edits is None else edits
    ranges = review.exempt
    if edits:
        if review.blocked:
            raise InputProblem("Resolve all findings before final edits. Undo final edits before changing earlier decisions.")
        known = ([[k, b] for _, b, k in parts] +
                 [[k, v] for k, v in zip(("UHID", "PERSON"), identity) if v] +
                 [[k, v] for k, v in row.get("source_terms", ())] +
                 [["MANUAL", term] for term in manual_terms])
        clean, ranges = final_review.apply_edits(clean, ranges, edits, scrubber, known)
    issue = quality_issue(raw) or quality_issue(clean)
    return dict(parts=parts, tail=raw[last:], clean=clean, counts=audit.counts,
                privacy_hints=[[kind, value] for kind, value in zip(("UHID", "PERSON"), identity) if value],
                source_terms=row.get("source_terms", []),
                flags=audit.flags, issue=issue, blocked=review.blocked, questions=review.questions,
                residual=review.residual, ranges=ranges, edits=edits, place_cues=final_review.place_cues(clean),
                status="unreviewed", manual_terms=list(manual_terms),
                candidate=None if issue or review.blocked else release.unreviewed(clean))


def revised_record(payload, scrubber):
    if not isinstance(payload, dict) or not isinstance(payload.get("text"), str):
        raise InputProblem("Expected the source text of one record.")
    if len(payload["text"]) > MAX_CHARS:
        raise InputProblem("This record exceeds the review size limit.")
    terms = payload.get("manual_terms")
    if not isinstance(terms, list) or len(terms) > 100 or any(
        not isinstance(term, str) or not term.strip() or len(term) > 500 for term in terms
    ):
        raise InputProblem("Use up to 100 literal masks of 1–500 characters per record.")
    source_terms = payload.get("source_terms", [])
    if not isinstance(source_terms, list) or len(source_terms) > 2000 or any(
        not isinstance(pair, list) or len(pair) != 2
        or pair[0] not in ("PERSON", "PERSON_PART", "UHID", "PHONE", "CONTACT", "ADDRESS", "OCCUPATION", "PRIVATE")
        or not isinstance(pair[1], str) or not 1 <= len(pair[1]) <= 1000
        for pair in source_terms
    ):
        raise InputProblem("Invalid structured identity fields.")
    edits = payload.get("edits", [])
    if not isinstance(edits, list):
        raise InputProblem("Invalid final review edits.")
    return inspect_record(payload, scrubber, manual_terms=terms, decisions=payload.get("decisions"), edits=edits)


def extract(payload, suffix, scrubber, language, *, private_dir=None):
    if suffix not in EXTENSIONS:
        raise InputProblem("Choose a TXT, CSV, JSONL, FHIR JSON, HL7, PDF, PNG or JPEG file.")
    if private_dir is not None:
        if not private_dir.is_dir() or (os.name == "posix" and
                (private_dir.stat().st_mode & 0o077 or private_dir.stat().st_uid != os.getuid())):
            raise InputProblem("Use a private directory owned by your account with owner-only access.")
    # There is no disk fallback, including on damaged input or OCR failure.
    return inspect_rows(read_records(payload, suffix, language, private_dir=private_dir), scrubber)


def inspect_rows(rows, scrubber):
    result = []
    chars = 0
    for row in rows:
        chars += len(row["text"])
        if len(result) >= MAX_ROWS or chars > MAX_CHARS:
            raise InputProblem("Split this file into batches of up to 250 records and one million characters.")
        result.append(inspect_record(row, scrubber))
    if not result:
        raise InputProblem("This file contains no records to review.")
    return result


class ReviewServer(ThreadingHTTPServer):
    daemon_threads = True
    # Scripts, local fonts and policy requests load concurrently on startup.
    request_queue_size = 32

    def __init__(self, port, scrubber, language, providers=None, fhir=None, *, allowed_chat=(), private_dir=None,
                 clipboard=True, hospital_mode=False):
        super().__init__(("127.0.0.1", port), Handler)
        self.scrubber = scrubber
        self.language = language
        self.fhir = fhir
        self.private_dir = private_dir
        self.hospital_mode = hospital_mode
        if hospital_mode:
            providers, allowed_chat, clipboard = {}, (), False
        self.providers = providers or {}
        self.clipboard = clipboard
        self.destinations = {name: "existing chat" for name in allowed_chat
                             if clipboard and name in ("ChatGPT", "Claude")}
        self.destinations.update({name: config[1] for name, config in self.providers.items()})
        self.preview_secret = secrets.token_bytes(32)

    def handle_error(self, request, client_address):
        # ThreadingHTTPServer otherwise prints tracebacks, including arbitrary
        # parser exception messages, to a potentially retained terminal log.
        print("Local request failed. Retry with a synthetic example.", file=sys.stderr)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        # Filenames and note content never belong in request logs.
        pass

    def send_data(self, status, body, content_type):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self'; "
                         "connect-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'none'; "
                         "frame-ancestors 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(body)

    def emit(self, status, obj):
        if status == 200:
            for group in obj if isinstance(obj, list) else [obj]:
                if not isinstance(group, dict):
                    continue
                for row in group.get("rows", [group]):
                    if not row.get("candidate") or "parts" not in row:
                        continue
                    source = "".join(a + b for a, b, _ in row["parts"]) + row["tail"]
                    known = ([[k, b] for _, b, k in row["parts"]] + row["privacy_hints"]
                             + list(row["source_terms"]) + [["MANUAL", t] for t in row["manual_terms"]])
                    row["inspection"] = release.inspection(
                        self.server.preview_secret, source, row["clean"], known, row["ranges"])
        self.send_data(status, json.dumps(obj).encode(), "application/json")

    def allowed(self):
        port = self.server.server_port
        host = self.headers.get("Host", "")
        return host in {f"127.0.0.1:{port}", f"localhost:{port}"} and self.headers.get(
            "Origin", "http://" + host) == "http://" + host

    def do_GET(self):
        if not self.allowed():
            return self.emit(403, {"error": "Open this page on localhost."})
        path = urlsplit(self.path).path
        if path == "/api/hims/options":
            return self.emit(200, hims.catalog(self.server.fhir is not None))
        if path == "/api/session":
            return self.emit(200, {"hospital_mode": self.server.hospital_mode,
                                   "languages": LANGUAGES, "ocr": self.server.language})
        if path == "/api/ai/options":
            return self.emit(200, {"providers": self.server.destinations, "clipboard": self.server.clipboard})
        if self.server.hospital_mode and path in ("/wardnote-extract.zip", "/wardnote-pharma.zip"):
            return self.emit(403, {"error": "AI sharing is disabled in hospital mode."})
        if path == "/wardnote-extract.zip":
            return self.send_data(200, ai.skill_archive(), "application/zip")
        if path == "/wardnote-pharma.zip":
            return self.send_data(200, ai.skill_archive("pharma"), "application/zip")
        if path == "/api/examples":
            return self.emit(200, [{"name": name, "rows": [inspect_record({"text": raw}, self.server.scrubber)]}
                                   for name, raw in SAMPLES.items()])
        file = ASSETS.get("/index.html" if path == "/" else path)
        if file is None:
            return self.emit(404, {"error": "Page not found."})
        mime = {".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8",
                ".html": "text/html; charset=utf-8", ".ttf": "font/ttf"}.get(file.suffix, "text/plain; charset=utf-8")
        self.send_data(200, file.read_bytes(), mime)

    def do_POST(self):
        if not self.allowed() or self.headers.get("X-Wardnote-Request") != "review":
            return self.emit(403, {"error": "Import through the local review page."})
        if self.path in {"/api/hims/check", "/api/hims/search", "/api/hims/read", "/api/hims/columns", "/api/hims/csv"}:
            return self.hims_request()
        if self.path in ("/api/review/revise", "/api/review/compare"):
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= MAX_BYTES:
                    return self.emit(413, {"error": "The review request exceeds the local size limit."})
                payload = read_json(self.rfile.read(length))
                if self.path.endswith("/compare"):
                    if not isinstance(payload, dict):
                        raise InputProblem("Expected a review.")
                    token = release.review_token(self.server.preview_secret, payload, comparing=True)
                    result = {"approval": token}
                    if payload["task"] == "notes":
                        result["row"] = conversation(payload["note"])
                    return self.emit(200, result)
                revised = revised_record(payload, self.server.scrubber)
                return self.emit(200, revised)
            except InputProblem as exc:
                return self.emit(422, {"error": str(exc)})
            except (ValueError, RecursionError):
                return self.emit(422, {"error": "Invalid review request."})
        if self.path in {"/api/ai/passages", "/api/ai/check", "/api/ai/validate", "/api/ai/send"}:
            return self.ai_request()
        if self.path in {"/api/evidence/suggest", "/api/evidence/approve"}:
            return self.evidence_request()
        match = re.fullmatch(r"/api/extract/([a-z0-9]+)", self.path)
        if not match:
            return self.emit(404, {"error": "Unknown action."})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > MAX_BYTES:
                return self.emit(413, {"error": "Choose a nonempty file up to 12 MiB."})
            # Only accept a language code from the local menu, never a path or OCR arguments.
            code = self.headers.get("X-Wardnote-OCR", "")
            if code and code not in LANGUAGES:
                raise InputProblem("Select an available OCR language.")
            language = LANGUAGES[code]["ocr"] if code else self.server.language
            result = extract(self.rfile.read(length), "." + match[1], self.server.scrubber, language,
                             private_dir=self.server.private_dir)
            self.emit(200, {"rows": result})
        except InputProblem as exc:
            self.emit(422, {"error": str(exc)})
        except (FileNotFoundError, subprocess.SubprocessError):
            self.emit(422, {"error": "OCR failed. Check that Tesseract and the selected language packs are installed."})
        except (ValueError, OSError, RuntimeError, csv.Error, ImportError, RecursionError):
            self.emit(422, {"error": "Could not read the file. Check its format, encoding and local dependencies."})


    def hims_request(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= MAX_BYTES:
                return self.emit(413, {"error": "The import request exceeds 12 MiB."})
            raw = self.rfile.read(length)
            if self.path.endswith(("/columns", "/csv")):
                source = raw.decode("utf-8-sig")
                if self.path.endswith("/columns"):
                    result = {"columns": hims.csv_reader(source).fieldnames}
                else:
                    # Map by column index so Unicode headers and sensitive
                    # column names never travel in HTTP headers or URLs.
                    indices = read_json(self.headers.get("X-Wardnote-Columns", "{}"))
                    columns = hims.csv_reader(source).fieldnames
                    if not isinstance(indices, dict) or any(
                        type(i) is not int or not 0 <= i < len(columns) for i in indices.values()
                    ):
                        raise InputProblem("Invalid CSV column selection.")
                    mapping = {k: columns[i] for k, i in indices.items()}
                    result = {"rows": inspect_rows(hims.csv_rows(source, mapping), self.server.scrubber)}
            else:
                client = self.server.fhir
                if client is None:
                    return self.emit(409, {"error": "Configure the hospital endpoint with --fhir-base to enable live reads."})
                if self.path.endswith("/check"):
                    readable, searches = client.capabilities()
                    result = {"types": sorted(readable.intersection(hims.TYPES))}
                    if searches:
                        result["searchable"] = sorted(searches)
                else:
                    request = hims.obj(read_json(raw))
                    if self.path.endswith("/search"):
                        result = client.search(request.get("type"), request.get("patient"))
                    else:
                        row = client.read(request.get("type"), request.get("id"), patient=request.get("patient"))
                        result = {"rows": inspect_rows([row], self.server.scrubber)}
            self.emit(200, result)
        except InputProblem as exc:
            self.emit(422, {"error": str(exc)})
        except (ValueError, OSError, RuntimeError, csv.Error, RecursionError, ImportError):
            self.emit(422, {"error": "Could not read the clinical export or hospital response. Check its format."})

    def evidence_request(self):
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 2_000_000:
                return self.emit(413, {"error": "Use a smaller note or response."})
            data = read_json(self.rfile.read(size))
            if not isinstance(data, dict):
                raise InputProblem("Expected a JSON object.")
            task = data.get("task")
            profile = evidence.profile_for(task)
            release.review_token(self.server.preview_secret, data)
            note = data.get("note")
            if not isinstance(note, str) or len(note) > ai.MAX_NOTE or quality_issue(note):
                raise InputProblem("Use one quality-eligible note of up to 40,000 characters.")
            if self.path.endswith("/suggest"):
                return self.emit(200, {"fields": evidence.fields(profile), "facts": evidence.suggest(note, profile)})
            if data.get("confirmed") is not True or not isinstance(data.get("known", []), list):
                raise InputProblem("Review the evidence and confirm the intended use.")
            result = reviewed_output(note, task, data.get("facts"), self.server.scrubber,
                                     known=data.get("known", []), record=data.get("record"),
                                     exempt=data["ranges"])
            self.emit(200, result)
        except InputProblem as exc:
            self.emit(422, {"error": str(exc)})
        except (ValueError, RecursionError):
            self.emit(422, {"error": "Invalid evidence request."})

    def ai_request(self):
        if self.server.hospital_mode:
            return self.emit(403, {"error": "AI sharing is disabled in hospital mode."})
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 2_000_000:
                return self.emit(413, {"error": "Use a smaller note or response."})
            data = read_json(self.rfile.read(size))
            if not isinstance(data, dict):
                raise InputProblem("Expected a JSON object.")
            profile = data.get("profile", "clinical")
            name = data.get("provider")
            if not isinstance(name, str) or name not in self.server.destinations:
                return self.emit(403, {"error": "External sharing is disabled for this destination."})
            if self.path in ("/api/ai/passages", "/api/ai/check"):
                release.review_token(self.server.preview_secret, data)
                expected = "clinical" if data["task"] == "notes" else evidence.profile_for(data["task"])
                if expected != profile:
                    raise InputProblem("Review the selected task again.")
                full = ai.note_text(data.get("note"))
                if self.path.endswith("/passages"):
                    return self.emit(200, {"passages": list(evidence.passages(full))})
                note, ranges = ai.excerpts(full, data.get("selected"), data["ranges"])
                result = ai.check(note, data["known"],
                                  self.server.scrubber, self.server.preview_secret, profile,
                                  exempt=ranges, destination=name)
            else:
                note = ai.checked_note(data, self.server.preview_secret)
                if self.path == "/api/ai/validate":
                    result = ai.validate_result(data.get("reply"), note, profile)
                else:
                    if not isinstance(name, str) or name not in self.server.providers:
                        return self.emit(403, {"error": "This API provider is disabled."})
                    if data.get("confirmed") is not True:
                        raise InputProblem("Confirm sharing the reviewed preview with this provider.")
                    result = ai.request_provider(name, self.server.providers[name], note, profile)
            self.emit(200, result)
        except InputProblem as exc:
            self.emit(422, {"error": str(exc)})
        except (ValueError, RecursionError):
            self.emit(422, {"error": "Invalid request data."})


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--private-dir", type=Path,
                        help="existing protected folder for the OCR process's temporary environment")
    parser.add_argument("--hospital-mode", action="store_true",
                        help="disable external AI and copying and confirm protected downloads")
    parser.add_argument("--no-clipboard", action="store_true", help="disable built-in copy and manual chat sharing")
    parser.add_argument("--blocklist", type=Path, default=DEFAULT_BLOCKLIST)
    parser.add_argument("--spacy-model", help="installed local English NER model")
    parser.add_argument("--ocr-language", default="eng")
    parser.add_argument("--fhir-base", help="approved hospital FHIR R4 base URL (optional WARDNOTE_FHIR_TOKEN)")
    parser.add_argument("--enable-ai-api", action="store_true", help="enable configured, separately billed provider APIs")
    parser.add_argument("--allow-ai", action="append", default=[], choices=["ChatGPT", "Claude", "OpenAI", "Anthropic"],
                        help="allow one institution-approved chat or API destination (repeatable)")
    args = parser.parse_args(argv)
    if args.hospital_mode and (args.enable_ai_api or args.allow_ai):
        parser.error("Hospital mode disables all AI destinations. Remove --allow-ai and --enable-ai-api.")
    try:
        places = load_blocklist(args.blocklist)
        analyzer = local_analyzer(args.spacy_model, places) if args.spacy_model else None
        providers = {k: v for k, v in (ai.configured_providers() if args.enable_ai_api else {}).items()
                     if args.enable_ai_api and k in args.allow_ai}
        if args.enable_ai_api and not providers:
            raise InputProblem("Choose --allow-ai OpenAI or --allow-ai Anthropic and configure its API key and model.")
        fhir = FhirClient(args.fhir_base, os.getenv("WARDNOTE_FHIR_TOKEN")) if args.fhir_base else None
        server = ReviewServer(args.port, Scrubber(places, analyzer=analyzer), args.ocr_language, providers, fhir,
                              allowed_chat=args.allow_ai, private_dir=args.private_dir, clipboard=not args.no_clipboard,
                              hospital_mode=args.hospital_mode)
    except (OSError, ImportError, ValueError, OverflowError) as exc:
        parser.exit(2, f"Could not start the review interface. {exc}\n")
    with server:
        if args.hospital_mode:
            print("Hospital mode. Imports use memory. External AI and clipboard copying are disabled. "
                  "Set your browser download location to protected storage. Files remain after clearing.")
        print(f"Wardnote is ready at http://127.0.0.1:{server.server_port}   (Ctrl+C to stop)", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
