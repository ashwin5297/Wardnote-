"""Prepare local batches and review evidence for pharma research or AI training."""
import argparse
import csv
import json
import os
import subprocess
import sys
import tempfile
from itertools import zip_longest
from pathlib import Path

import batch_scrub
from src import ai, evidence, release
from src.json_input import read_json
from src.export_medgemma import conversation, quality_issue, reviewed_output, write_row
from src.scrubber import DEFAULT_BLOCKLIST, InputProblem, Scrubber, load_blocklist


def visible(text):
    return "".join(c if c.isprintable() or c == "\n" else repr(c)[1:-1] for c in text)


def select_evidence(note, task):
    profile = evidence.profile_for(task)
    suggestions = evidence.suggest(note, profile)
    selected = {key: [] for key in suggestions}
    for key, quotes in suggestions.items():
        for quote in quotes:
            print(f"\n{evidence.fields(profile)[key]}\n{visible(quote)}")
            if input("Keep this quotation? [y/N] ").lower() == "y":
                selected[key].append(quote)
    return selected


def review(folder, target, task="notes", blocklist=DEFAULT_BLOCKLIST, *, source=None, ocr_language="eng"):
    manifest = release.read_manifest(folder)
    if target.exists():
        raise FileExistsError()
    if source is None:
        raise InputProblem("Supply the original input with --source to compare each unreviewed record.")
    blackout = any(isinstance(item, dict) and item.get("blackout") for item in manifest)
    originals = enumerate(batch_scrub.original_records(source, ocr_language, blackout), 1)
    print("Private review shows source identifiers. Keep terminal logging off. "
          "Use encrypted, non-syncing storage. Staging files and exports persist after review.")
    if task not in ("notes", *evidence.TASKS):
        raise InputProblem("Unsupported task.")
    if task == "pharma" and target.suffix.lower() not in (".csv", ".json"):
        raise InputProblem("Choose a .csv or .json file for pharma research.")
    scrubber = Scrubber(load_blocklist(blocklist))
    approved = 0
    # Publish only a complete output, without replacing an existing file.
    with tempfile.TemporaryDirectory(dir=target.parent, prefix=".wardnote-") as stage:
        pending = Path(stage) / "review"
        with os.fdopen(os.open(pending, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600),
                       "w", encoding="utf-8", newline="") as out:
            csv_output = task == "pharma" and target.suffix.lower() == ".csv"
            if task == "pharma":
                out.write(evidence.CSV_HEADER if csv_output else "[")
            with (folder / "candidates.jsonl").open(encoding="utf-8") as candidates:
                for record, (line, info) in enumerate(zip_longest(candidates, manifest), 1):
                    if not line or not isinstance(info, dict):
                        raise InputProblem("Incomplete or altered batch. Import the original files again.")
                    data = read_json(line)
                    note = data.get("text") if isinstance(data, dict) else None
                    ranges = info.get("ranges")
                    if (not isinstance(note, str) or not isinstance(ranges, list) or quality_issue(note)
                            or data != release.unreviewed(note)
                            or release.fingerprint(note, ranges) != info.get("fingerprint")):
                        raise InputProblem("Candidate changed. Import the original files again.")
                    if ai.privacy_findings(note, [], scrubber, ranges)["findings"]:
                        raise InputProblem("Possible identifiers remain. Review locally and prepare again.")
                    number = info.get("row")
                    if type(number) is not int or not isinstance(info.get("salt"), str):
                        raise InputProblem("Invalid review manifest. Prepare a fresh batch.")
                    original = next((value for i, value in originals if i == number), None)
                    if original is None or release.source_digest(original, info["salt"]) != info.get("source_digest"):
                        raise InputProblem("Original source mismatch. Prepare a fresh batch from the correct input.")
                    print(f"\nRow {number} · Unreviewed · Private source\n" + visible(original["text"]))
                    print("\nProposed output\n" + visible(note))
                    print("Check names in every script, contacts, rare age and occupation combinations, "
                          "and the meaning of doses and denials. Skip any uncertain row.")
                    if input("Type COMPARED after checking both texts, or Enter to skip: ") != "COMPARED":
                        continue
                    if task == "notes":
                        result = {"row": conversation(note)}
                    else:
                        facts = select_evidence(note, task)
                        try:
                            result = reviewed_output(note, task, facts, scrubber, record=record, exempt=ranges)
                        except InputProblem as exc:
                            print(f"Skipped record {record}. {exc}")
                            continue
                    purpose = "selected research quotations" if task == "pharma" else "training example"
                    if input(f"Type APPROVE to export the {purpose}, or Enter to skip: ") != "APPROVE":
                        continue
                    if csv_output:
                        out.write(result["csv"])
                    elif task == "pharma":
                        out.write((",\n" if approved else "") + json.dumps(result["row"], ensure_ascii=False))
                    else:
                        write_row(out, result["row"])
                    approved += 1
            if task == "pharma" and not csv_output:
                out.write("]\n")
        os.link(pending, target)
    print(f"Exported {approved} reviewed records.")


def main():
    if sys.argv[1:2] == ["ui"]:
        from src.ui import main as ui_main
        ui_main(sys.argv[2:])
        return
    if sys.argv[1:2] == ["prepare"]:
        batch_scrub.main(sys.argv[2:])
        return
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("prepare", help="prepare candidates (use prepare --help for options)")
    sub.add_parser("ui", help="launch the local browser review interface")
    p = sub.add_parser("review", help="inspect and approve candidates")
    p.add_argument("folder", type=Path)
    p.add_argument("target", type=Path)
    p.add_argument("--source", required=True, type=Path, help="original file or folder supplied to prepare")
    p.add_argument("--ocr-language", default="eng", help="use the same OCR language as prepare")
    p.add_argument("--task", choices=["notes", *evidence.TASKS], default="notes",
                   help="notes, clinical or medications for training JSONL, pharma for research CSV or JSON")
    p.add_argument("--blocklist", type=Path, default=DEFAULT_BLOCKLIST)
    args = parser.parse_args()
    try:
        review(args.folder, args.target, args.task, args.blocklist,
               source=args.source, ocr_language=args.ocr_language)
    except InputProblem as exc:
        parser.exit(2, f"{exc}\n")
    except (OSError, EOFError, ValueError, IndexError, KeyError, TypeError, RecursionError,
            RuntimeError, subprocess.SubprocessError, csv.Error):
        parser.exit(2, "Review failed. Check the batch and choose a new output file.\n")


if __name__ == "__main__":
    main()
