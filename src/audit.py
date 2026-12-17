from collections import Counter
import json
import re

from .release import VERSION


def masked_context(text):
    # A closed vocabulary retains field labels while suppressing even missed
    # names, numbers, arbitrary Unicode, and punctuation in the source.
    safe = {"patient", "name", "phone", "date", "discharge", "admission", "ward",
            "hospital", "address", "review", "follow", "up", "visited", "at"}
    return " ".join(t if t in safe else "…" for t in re.findall(r"\w+", text.lower()))


class Audit:
    def __init__(self):
        self.counts = Counter(dict.fromkeys(["UHID", "ABHA", "AADHAAR", "PHONE", "PERSON", "DATE"], 0))
        self.flags = []
        self.rows = Counter()
        self.verified_rows = []

    def record(self, number, text, hits):
        for hit in hits:
            self.counts[hit.kind] += 1
            if .40 <= hit.score <= .65:
                left = masked_context(text[max(0, hit.start-30):hit.start])
                right = masked_context(text[hit.end:hit.end+30])
                self.flags.append(dict(row=number, entity=hit.kind, score=hit.score,
                                       masked_context=f"{left} <{hit.kind}> {right}".strip()))

    def write(self, path):
        path.write_text(json.dumps(dict(status="unreviewed", entity_counts=self.counts, low_confidence=self.flags,
                                        rows=self.rows, review_version=VERSION,
                                        verified_rows=self.verified_rows), indent=2, ensure_ascii=False), encoding="utf-8")
