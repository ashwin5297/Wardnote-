"""Offline synthetic regression benchmark. Never approve or export a note."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import sys

from jsonschema import Draft202012Validator

from .final_review import REPLACEMENTS
from .json_input import read_json
from .scrubber import Scrubber
from .ui import inspect_record, revised_record

DATA = Path(__file__).with_name("benchmarks") / "v1"
MAX_BYTES = 4 * 1024 * 1024


class InvalidCase(ValueError):
    """Only fixed diagnostic labels are safe to print."""


def bounds(span):
    return span["start"], span["start"] + len(span["value"])


def validate_spans(case):
    text = case["text"]
    if "\r" in text or "\n" in case["case_id"] or type(case["schema_version"]) is not int:
        raise InvalidCase("invalid version, ID or line endings")
    text.encode("utf-8")  # reject unpaired surrogates
    occupied = set()
    confirmed = set()
    for key in ("sensitive", "clinical", "confirm_clinical"):
        for span in case[key]:
            start, end = bounds(span)
            if (type(start) is not int or not span["value"].strip()
                    or text[start:end] != span["value"]):
                raise InvalidCase("annotation does not match source")
            if key == "confirm_clinical":
                if not any(a <= start < end <= b for a, b in map(bounds, case["clinical"])):
                    raise InvalidCase("confirmation outside clinical annotation")
                seen = confirmed
            else:
                seen = occupied
            if not seen.isdisjoint(range(start, end)):
                raise InvalidCase("overlapping annotations")
            seen.update(range(start, end))
    targets = {s["value"] for s in case["sensitive"]}
    for edit in case["review_edits"]:
        value = edit["text"]
        if value not in targets or text.find(value) != text.rfind(value):
            raise InvalidCase("edits must target a unique sensitive annotation")
        targets.remove(value)


def load_cases(path, schema):
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema)
    cases, ids, notes = [], set(), set()
    with path.open("rb") as source:
        data = source.read(MAX_BYTES + 1)
    if not data or len(data) > MAX_BYTES:
        raise InvalidCase("expected a nonempty JSONL file up to 4 MiB")
    for n, line in enumerate(data.splitlines(), 1):
        if n > 1000:
            raise InvalidCase("too many records")
        try:
            case = read_json(line.decode("utf-8"))
            if not validator.is_valid(case):
                raise InvalidCase("schema mismatch")
            validate_spans(case)
            if case["case_id"] in ids or case["text"] in notes:
                raise InvalidCase("duplicate ID or note")
        except InvalidCase as exc:
            raise InvalidCase(f"line {n}, {exc}") from None
        except (ValueError, RecursionError, OverflowError):
            raise InvalidCase(f"line {n}, invalid UTF-8 or JSON") from None
        cases.append(case)
        ids.add(case["case_id"])
        notes.add(case["text"])
    return cases


def source_map(text, result):
    """Map output characters back to source positions. Insertions have no origin."""
    positions, pieces = [], []
    cursor = 0
    for prefix, value, kind in result["parts"]:
        if not text.startswith(prefix + value, cursor):
            raise ValueError("Source mismatch")
        positions.extend(range(cursor, cursor + len(prefix)))
        tag = f"<{kind}>"
        positions.extend([None] * len(tag))
        pieces.extend((prefix, tag))
        cursor += len(prefix) + len(value)
    positions.extend(range(cursor, len(text)))
    pieces.append(text[cursor:])
    if "".join(pieces) != result["clean"]:
        raise ValueError("Proposal mismatch")
    return positions


def score(case, positions):
    remaining = set(positions)
    removed = sum(remaining.isdisjoint(range(a, b)) for a, b in map(bounds, case["sensitive"]))
    intact = sum(remaining.issuperset(range(a, b)) for a, b in map(bounds, case["clinical"]))
    return removed, intact


def evaluate(case, scrubber):
    text = case["text"]
    initial = inspect_record({"text": text}, scrubber)
    masked, kept = score(case, source_map(text, initial))
    gap = masked < len(case["sensitive"])
    hold = case["expected"] == "blocked"
    results = Counter(
        notes=1, sensitive=len(case["sensitive"]), clinical=len(case["clinical"]),
        initial_fully_masked=masked, initial_clinical_intact=kept,
        initial_notes_with_gaps=int(gap),
        initial_candidates_with_gaps=int(gap and initial["candidate"] is not None),
        expected_holds=int(hold), initial_holds=int(initial["blocked"]),
        unexpected_status=int(initial["blocked"] != hold or initial["issue"] is not None),
        initial_questions=len(initial["questions"]),
        scripted_fully_masked=0, scripted_clinical_intact=0, scripted_edits=0,
        scripted_failures=0,
    )
    # Each confirmation refers to a particular occurrence, never a global exemption.
    confirm = {f"{a}-{b}" for a, b in map(bounds, case["confirm_clinical"])}
    decisions = {q["id"]: "clinical" if q["id"] in confirm else "mask" for q in initial["questions"]}
    payload = {"text": text, "decisions": decisions, "manual_terms": [], "edits": []}
    result = revised_record(payload, scrubber)
    positions = source_map(text, result)
    for edit in case["review_edits"]:
        value, proposal = edit["text"], result["clean"]
        start = proposal.find(value)
        original = text.index(value)
        if (start < 0 or start != proposal.rfind(value)
                or positions[start:start+len(value)] != list(range(original, original+len(value)))):
            raise ValueError("Stale edit")
        payload["edits"].append({**edit, "start": start})
        result = revised_record(payload, scrubber)
        replacement = REPLACEMENTS[edit["action"]]
        if result["clean"] != proposal[:start] + replacement + proposal[start+len(value):]:
            raise ValueError("Edit mismatch")
        positions[start:start+len(value)] = [None] * len(replacement)
    masked, kept = score(case, positions)
    candidate = result["candidate"]
    success = (candidate is not None and candidate["status"] == "unreviewed"
               and not result["blocked"] and not result["issue"] and confirm <= decisions.keys()
               and masked == results["sensitive"] and kept == results["clinical"])
    results.update(scripted_fully_masked=masked, scripted_clinical_intact=kept,
                   scripted_edits=len(payload["edits"]), scripted_failures=int(not success))
    return results


def digest(value):
    canonical = json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def run(cases, schema, *, bundled=False):
    scrubber = Scrubber()
    totals, suites = Counter(), defaultdict(Counter)
    scores = []
    for n, case in enumerate(cases, 1):
        try:
            counts = evaluate(case, scrubber)
        except Exception:
            # Do not forward library exception messages or silently drop a case.
            raise InvalidCase(f"line {n}, unable to reproduce review") from None
        totals.update(counts)
        suites[case["suite"]].update(counts)
        scores.append(counts)
    report = {"benchmark_version": 1, "dataset": "bundled" if bundled else "custom",
              "totals": totals, "suites": suites}
    if bundled:
        report.update(cases_sha256=digest(cases), schema_sha256=digest(schema),
                      scores_sha256=digest(scores))
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description="Exercise local text review with synthetic cases only.")
    parser.add_argument("--cases", type=Path, help="local synthetic v1 JSONL (default: bundled)")
    parser.add_argument("--json", action="store_true", help="write only aggregate JSON to stdout")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--validate-only", action="store_true", help="validate schema and annotations only")
    mode.add_argument("--check", action="store_true", help="also compare bundled scores with frozen v1")
    args = parser.parse_args(argv)
    if args.check and args.cases:
        parser.error("--check requires the bundled synthetic cases")
    try:
        schema = read_json((DATA / "schema.json").read_bytes())
        cases = load_cases(args.cases or DATA / "cases.jsonl", schema)
        if args.validate_only:
            print(json.dumps({"validated": len(cases)}) if args.json else f"Validated {len(cases)} synthetic cases.")
            return
        report = run(cases, schema, bundled=args.cases is None)
        drift = args.check and report != read_json((DATA / "expected.json").read_bytes())
    except InvalidCase as exc:
        parser.exit(2, f"Benchmark stopped, {exc}.\n")
    except Exception:
        parser.exit(2, "Cannot read or run the benchmark. Check installation and input.\n")
    counts = report["totals"]
    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        print(f"Synthetic v1 · {counts['notes']} notes · {counts['initial_holds']} initial holds")
        for stage in ("initial", "scripted"):
            print(f"{stage.capitalize()} · {counts[stage+'_fully_masked']}/{counts['sensitive']} sensitive spans removed"
                  f" · {counts[stage+'_clinical_intact']}/{counts['clinical']} clinical spans intact")
        print(f"{counts['initial_notes_with_gaps']} initial notes still contained labelled clues,"
              f" including {counts['initial_candidates_with_gaps']} unblocked proposals.")
        print("Scripted edits use the answer key. No independent evaluation or approval.")
    if drift:
        parser.exit(1, "Frozen v1 results differ. Investigate before updating evidence.\n")
    if counts["unexpected_status"] or counts["scripted_failures"]:
        parser.exit(1, "Unexpected review status or unresolved scripted cases.\n")
    if args.check and not args.json:
        print("Matches frozen v1.")
