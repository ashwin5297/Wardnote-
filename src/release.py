"""Local release checks shared by the review desk, batch processor and PDF writer."""
from dataclasses import dataclass
import hashlib
import hmac
import json

from .json_input import read_json
from . import ai
from .scrubber import InputProblem, scrub_record

VERSION = 3


@dataclass
class Review:
    clean: str
    hits: list
    questions: list
    exempt: list
    residual: dict

    @property
    def blocked(self):
        return bool(self.residual or any(q["decision"] is None for q in self.questions))

    def trimmed_ranges(self):
        left = len(self.clean) - len(self.clean.lstrip())
        return [[a-left, b-left] for a, b in self.exempt]


def evaluate(row, scrubber, *, manual_terms=(), decisions=None):
    questions, exempt = [], []
    clean, hits = scrub_record(scrubber, row, manual_terms=manual_terms, decisions=decisions,
                               questions=questions, exempt=exempt)
    known = [[kind, row[key]] for kind, key in (("UHID", "patient_id"), ("PERSON", "patient_name"))
             if row.get(key)]
    known.extend([kind, value] for kind, value in row.get("source_terms", ()))
    known.extend([m.kind, row["text"][m.start:m.end]] for m in hits)
    known.extend(["MANUAL", term] for term in manual_terms)
    findings = ai.privacy_findings(clean, known, scrubber, exempt)["findings"]
    return Review(clean, hits, questions, exempt, findings)


def fingerprint(note, ranges):
    return hashlib.sha256(json.dumps([VERSION, note, ranges], ensure_ascii=False).encode()).hexdigest()


def receipt(secret, note, ranges):
    # Never trust an arbitrary browser-supplied exemption. Bind occurrence
    # positions to the exact approved text and this running server.
    return hmac.digest(secret, fingerprint(note, ranges).encode(), "sha256").hex()


def verified_ranges(body, secret):
    ranges = body.get("ranges", [])
    if not ranges:
        return ()
    signature = body.get("receipt")
    if (not isinstance(signature, str) or not signature.isascii() or
            not hmac.compare_digest(signature, receipt(secret, body.get("note"), ranges))):
        raise InputProblem("The reviewed text changed. Check the record again.")
    return ranges


def read_manifest(folder):
    path = folder / "deid_audit_report.json"
    if not path.is_file():
        raise InputProblem("Incomplete batch. Import the source files again.")
    data = read_json(path.read_bytes())
    if (not isinstance(data, dict) or data.get("review_version") != VERSION
            or not isinstance(data.get("verified_rows"), list)):
        raise InputProblem("This batch predates the current checks. Import the original files again.")
    return data["verified_rows"]
