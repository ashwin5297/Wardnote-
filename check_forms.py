"""Exercise synthetic hospital layouts locally. Uses only core dependencies."""
import argparse
from itertools import product
from pathlib import Path

from src import ai
from src.json_input import read_json
from src.scrubber import DEFAULT_BLOCKLIST, Scrubber, load_blocklist, local_analyzer
from src.ui import inspect_record, revised_record


NAMES = ("Patient name", "नाम", "मरीज का नाम", "患者姓名", "اسم المريض", "Nom du patient")
PERSON = ("syntheticgiven", "syntheticfamily")
IDS = {
    "MRN": "SYN-881", "NHS number": "123 456 7890", "CPF": "111.222.333-00",
    "Aadhaar": "0000 0000 0000", "ABHA": "00-1111-2222-3333", "PAN": "ABCDE0000F",
    "NHI": "SYN4567", "UHID": "SYN-888",
}
GAPS = (" ", "\n  ", "\r\n\r\n", "\n" * 4)
COLUMNS = (" ", ", ", "\t", " | ", "\n")
CLINICAL = ("Drug name: metformin", "Dose: 500 mg", "No adverse reactions were reported.")


def validate_site(path, scrubber):
    """Check locally authored synthetic examples without printing any note text."""
    total = 0
    with path.open(encoding="utf-8-sig") as stream:
        for number, line in enumerate(stream, 1):
            if not line.strip():
                continue
            try:
                case = read_json(line)
                text, masks, retained = case["text"], case["must_mask"], case["must_keep"]
                if (not isinstance(text, str) or not all(isinstance(items, list) and items
                        for items in (masks, retained))
                        or not all(isinstance(t, str) and t.strip() and t in text for t in masks + retained)
                        or case["expected"] not in ("blocked", "unreviewed")):
                    raise ValueError()
                clinical = case.get("confirm_clinical", [])
                changes = case.get("review_edits", [])
                if (not isinstance(changes, list) or not isinstance(clinical, list)
                        or not all(isinstance(edit, dict) and set(edit) == {"text", "action"}
                                   and edit["text"] in masks for edit in changes)
                        or not all(isinstance(t, str) and t and any(t in item for item in retained)
                                   for t in clinical)):
                    raise ValueError()
                row = inspect_record(case, scrubber)
                checks = [row]
                questions = row["questions"]
                if any(sum(q["value"] == t for q in questions) != 1 for t in clinical):
                    raise ValueError()
                decisions = {q["id"]: "clinical" if q["value"] in clinical else "mask" for q in questions}
                if questions:
                    # Repeat the original failure sequence. An age decision must
                    # not release another, unresolved identifier.
                    age_only = {q["id"]: "mask" for q in questions if q["kind"] == "AGE"}
                    if 0 < len(age_only) < len(questions):
                        partial = inspect_record(case, scrubber, decisions=age_only)
                        if not partial["blocked"] or partial["candidate"]:
                            raise ValueError()
                        checks.append(partial)
                    checks.append(inspect_record(case, scrubber, decisions=decisions))
                # Explicitly separate detector assertions from simulated local review.
                automatic = [t for t in masks if t not in {edit["text"] for edit in changes}]
                if any(t.casefold() in result["clean"].casefold() for result in checks for t in automatic):
                    raise ValueError()
                resolved = checks[-1]
                if not resolved["candidate"]:
                    raise ValueError()
                edits = []
                for edit in changes:
                    note = checks[-1]["clean"]
                    if note.count(edit["text"]) != 1:
                        raise ValueError()
                    edits.append({**edit, "start": note.index(edit["text"])})
                    checks.append(revised_record({**case, "manual_terms": [], "decisions": decisions,
                                                  "edits": edits}, scrubber))
            except (KeyError, TypeError, ValueError, RecursionError):
                raise ValueError(f"Check the synthetic case on line {number}.") from None
            final = checks[-1]
            if not final["candidate"] or any(t.casefold() in final["clean"].casefold() for t in masks):
                raise ValueError(f"Line {number} retained a private value.")
            if any(t not in result["clean"] for result in checks for t in retained
                   if not result["blocked"] or not any(word in t for word in clinical)):
                raise ValueError(f"Line {number} lost clinical content.")
            if row["issue"] or row["blocked"] != (case["expected"] == "blocked"):
                raise ValueError(f"Line {number} has an unexpected review state.")
            total += 1
    if not total:
        raise ValueError("Supply at least one synthetic case.")
    return total


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site-cases", type=Path, help="local synthetic JSONL, one labelled example per row")
    parser.add_argument("--blocklist", type=Path, default=DEFAULT_BLOCKLIST)
    parser.add_argument("--spacy-model", help="optional installed model for site cases")
    args = parser.parse_args()
    if args.site_cases:
        try:
            places = load_blocklist(args.blocklist)
            analyzer = local_analyzer(args.spacy_model, places) if args.spacy_model else None
            count = validate_site(args.site_cases, Scrubber(places, analyzer=analyzer))
        except (OSError, ImportError, UnicodeError):
            parser.exit(1, "Check the local fixture, blocklist, encoding and installed dependencies.\n")
        except ValueError as exc:
            parser.exit(1, f"FAILED {exc}\n")
        print(f"PASS {count} synthetic site cases")
        return
    scrubber = Scrubber()
    cases = product(NAMES, IDS.items(), GAPS, COLUMNS)
    tested = 0
    for name, (label, value), gap, column in cases:
        tested += 1
        source = (f"{name}:{gap}{' '.join(PERSON)}{column}{label}:{gap}{value}{column}"
                  + "\n".join(CLINICAL))
        row = inspect_record({"text": source}, scrubber)
        failure = f"Check synthetic layout {tested} in check_forms.py"
        if not row["candidate"]:
            raise RuntimeError(failure + " (unexpected block)")
        candidate = row["candidate"]["text"]
        known = [[kind, text] for _, text, kind in row["parts"]]
        if ai.privacy_findings(candidate, known, scrubber)["findings"]:
            raise RuntimeError(failure + " (possible identifier)")
        for text in (row["clean"], candidate):
            if any(term in text for term in (*PERSON, value)):
                raise RuntimeError(failure + " (identifier retained)")
            if not all(field in text for field in CLINICAL):
                raise RuntimeError(failure + " (clinical field missing)")
    print(f"PASS {tested} synthetic layouts, unreviewed candidates and local privacy checks")


if __name__ == "__main__":
    main()
