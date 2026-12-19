"""Local release checks shared by the review desk, batch processor and PDF writer."""
from dataclasses import dataclass
import hashlib
import hmac
import json

from .json_input import read_json
from . import ai, final_review
from .scrubber import InputProblem, scrub_record

VERSION = 8


def unreviewed(note):
    # Staging files must never double as a trainable conversation dataset.
    return {"status": "unreviewed", "text": note.strip()}


def source_digest(row, salt):
    """Include identity hints even when the same template is used for many patients."""
    payload = json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(bytes.fromhex(salt) + payload.encode("utf-8")).hexdigest()


def _signed(secret, *values):
    payload = json.dumps([VERSION, *values], separators=(",", ":"), ensure_ascii=False)
    return hmac.digest(secret, payload.encode(), "sha256").hex()


def inspection(secret, source, note, known, ranges):
    return _signed(secret, "inspection", source, note, known, ranges)


def _matches(value, expected):
    return isinstance(value, str) and value.isascii() and hmac.compare_digest(value, expected)


def review_token(secret, data, *, comparing=False):
    """Tie a local comparison to one eligible revision, identity context and task."""
    task = data.get("task")
    if task not in ("notes", "clinical", "medications", "pharma"):
        raise InputProblem("Choose a review task.")
    note, known, ranges = (data.get(key) for key in ("note", "known", "ranges"))
    stamp = data.get("inspection")
    token = _signed(secret, "approval", stamp, task, note, known, ranges)
    if comparing:
        checks = data.get("risk_checks")
        if (not isinstance(checks, dict) or set(checks) != set(final_review.CHECKS)
                or any(value is not True for value in checks.values())):
            raise InputProblem("Check each re-identification risk for this version before approving.")
        if data.get("authorized") is not True:
            raise InputProblem("Confirm authorization to review this record for the selected task.")
        if data.get("compared") is not True or not _matches(
                stamp, inspection(secret, data.get("source"), note, known, ranges)):
            raise InputProblem("Compare the current source and output before approving.")
    elif not _matches(data.get("approval"), token):
        raise InputProblem("Approve this version for the selected task first.")
    return token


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


def read_manifest(folder):
    path = folder / "deid_audit_report.json"
    if not path.is_file():
        raise InputProblem("Incomplete batch. Import the source files again.")
    data = read_json(path.read_bytes())
    if (not isinstance(data, dict) or data.get("review_version") != VERSION or data.get("status") != "unreviewed"
            or not isinstance(data.get("verified_rows"), list)
            or any(not isinstance(item, dict) or "pdf_preview" not in item
                   or item["pdf_preview"] not in (None, "unreviewed") for item in data["verified_rows"])):
        raise InputProblem("This batch predates the current checks. Import the original files again.")
    return data["verified_rows"]
