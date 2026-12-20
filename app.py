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
from src import ai, evidence, final_review, release
from src.json_input import read_json
from src.languages import LANGUAGES
from src.export_medgemma import conversation, quality_issue, reviewed_output, write_row
from src.scrubber import DEFAULT_BLOCKLIST, InputProblem, Scrubber, load_blocklist, local_analyzer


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


def staged_records(folder, source, ocr_language, scrubber):
    manifest = release.read_manifest(folder)
    if source is None:
        raise InputProblem("Supply the original input with --source to compare each unreviewed record.")
    blackout = any(isinstance(item, dict) and item.get("pdf_preview") == "unreviewed" for item in manifest)
    if blackout:
        print("UNREVIEWED PDF previews may contain identifiers. Text edits and approval do not "
              "change or release PDFs. Never share the staging folder.")
    originals = enumerate(batch_scrub.original_records(source, ocr_language, blackout), 1)
    with (folder / "candidates.jsonl").open(encoding="utf-8") as candidates:
        for line, info in zip_longest(candidates, manifest):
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
            yield number, original["text"], note, ranges


def review(folder, target, task="notes", blocklist=DEFAULT_BLOCKLIST, *, source=None, ocr_language="eng", review_language="en"):
    if target.resolve().is_relative_to(folder.resolve()):
        raise InputProblem("Save the approved export outside the private staging folder.")
    scrubber = Scrubber(load_blocklist(blocklist))
    rows = staged_records(folder, source, ocr_language, scrubber)
    print("Staging files and exports persist after review.")
    export_review(rows, target, task, scrubber, review_language)


def direct_records(files, ocr_language, scrubber):
    """Process one original at a time without writing unreviewed candidates."""
    number = 0
    for path in files:
        for row in batch_scrub.records(path, ocr_language):
            number += 1
            review = batch_scrub.prepare_record(row, scrubber, number, interactive=True)
            if quality_issue(row["text"]) or quality_issue(review.clean):
                print(f"Skipped source row {number} after the length and OCR check.")
                continue
            yield number, row["text"], review.clean.strip(), review.trimmed_ranges()
    if not number:
        raise InputProblem("No clinical records found.")


def review_direct(source, target, task="notes", blocklist=DEFAULT_BLOCKLIST, *, ocr_language="eng", spacy_model=None, review_language="en"):
    places = load_blocklist(blocklist)
    analyzer = local_analyzer(spacy_model, places) if spacy_model else None
    scrubber = Scrubber(places, analyzer=analyzer)
    files = batch_scrub.input_files(source)
    rows = direct_records(files, ocr_language, scrubber)
    print("Direct review creates no candidate files. The approved export persists.")
    export_review(rows, target, task, scrubber, review_language)


def compare_version(number, raw, original, original_ranges, scrubber, review_language="en"):
    """Require comparison of the latest revision in both terminal workflows."""
    labels = LANGUAGES[review_language]
    note, ranges, edits = original, original_ranges, []
    while True:
        print(f"\nRow {number} · Unreviewed · Private source\n" + visible(raw))
        print("\nProposed output\n" + visible(note))
        print("\n" + labels["title"])
        for item in labels["checks"].values():
            print(" • " + item)
        cues = final_review.place_cues(note)
        if cues:
            print("Check place descriptions near " + ", ".join(map(visible, cues)))
        print("Check names in every script, contacts, doses, negations and clinical timelines. "
              "Skip any uncertain row.")
        choice = input("Type COMPARED to confirm authorization, all four checks and comparison of this "
                       "version, EDIT to change it, UNDO to revert the last change, or Enter to skip: ")
        if choice == "COMPARED":
            return note, ranges
        if choice == "UNDO" and edits:
            proposed = edits[:-1]
        elif choice == "EDIT":
            phrase = input("Exact phrase in the proposed output: ")
            if not phrase.strip() or phrase not in note:
                print("No matching phrase. No change applied.")
                continue
            start = note.index(phrase)
            count = note.count(phrase)
            if count > 1:
                occurrence = input(f"Which occurrence (1 to {count})? ")
                if not occurrence.isdecimal() or len(occurrence) > 8 or not 1 <= int(occurrence) <= count:
                    print("Invalid occurrence. No change applied.")
                    continue
                for _ in range(int(occurrence) - 1):
                    start = note.index(phrase, start + len(phrase))
            for key, value in labels["replacements"].items():
                print(f"  {key} → {value}")
            action = input("Type the replacement key: ").strip().lower()
            proposed = edits + [dict(start=start, text=phrase, action=action, language=review_language)]
        else:
            return None
        try:
            note, ranges = final_review.apply_edits(original, original_ranges, proposed, scrubber, [])
            edits = proposed
        except InputProblem as exc:
            print(f"No change applied. {exc}")


def export_review(rows, target, task, scrubber, review_language="en"):
    if target.name.rstrip(" .").lower().endswith(".pdf"):
        raise InputProblem("PDF release is disabled. Only the reviewed text or evidence can be exported.")
    if target.exists():
        raise FileExistsError()
    print("Private review shows source identifiers. Turn off terminal logging. "
          "Use private, encrypted storage outside cloud sync.")
    print("Approved export will persist at " + visible(str(target.resolve())))
    if task not in ("notes", *evidence.TASKS):
        raise InputProblem("Unsupported task.")
    if task == "pharma" and target.suffix.lower() not in (".csv", ".json"):
        raise InputProblem("Choose a .csv or .json file for pharma research.")
    approved = 0
    # Publish only a complete output, without replacing an existing file.
    with tempfile.TemporaryDirectory(dir=target.parent, prefix=".wardnote-") as stage:
        pending = Path(stage) / "review"
        with os.fdopen(os.open(pending, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600),
                       "w", encoding="utf-8", newline="") as out:
            csv_output = task == "pharma" and target.suffix.lower() == ".csv"
            if task == "pharma":
                out.write(evidence.CSV_HEADER if csv_output else "[")
            for record, (number, raw, note, ranges) in enumerate(rows, 1):
                compared = compare_version(number, raw, note, ranges, scrubber, review_language)
                if not compared:
                    continue
                note, ranges = compared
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
                if task != "notes":
                    print("Selected evidence for this task")
                    for key, quotes in result["facts"].items():
                        for quote in quotes:
                            print(f"{key} · {visible(quote)}")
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
    if sys.argv[1:2] == ["benchmark"]:
        from src.benchmark import main as benchmark_main
        benchmark_main(sys.argv[2:])
        return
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
    sub.add_parser("benchmark", help="measure synthetic text review (use benchmark --help for options)")
    p = sub.add_parser("review", help="inspect and approve candidates")
    p.add_argument("folder", type=Path)
    p.add_argument("--source", required=True, type=Path, help="original file or folder supplied to prepare")
    direct = sub.add_parser("review-direct", help="review originals in memory without creating a staging batch")
    direct.add_argument("source", type=Path, help="original file or flat folder")
    direct.add_argument("--spacy-model", help="installed English spaCy model for Presidio")
    for command in (p, direct):
        command.add_argument("target", type=Path)
        command.add_argument("--review-language", choices=LANGUAGES, default="en", help="final risk checks and replacements")
        command.add_argument("--ocr-language", default="eng", help="OCR language used for the source")
        command.add_argument("--task", choices=["notes", *evidence.TASKS], default="notes",
                             help="notes, clinical or medications for training JSONL, pharma for research CSV or JSON")
        command.add_argument("--blocklist", type=Path, default=DEFAULT_BLOCKLIST)
    args = parser.parse_args()
    try:
        if args.command == "review-direct":
            review_direct(args.source, args.target, args.task, args.blocklist,
                          ocr_language=args.ocr_language, spacy_model=args.spacy_model, review_language=args.review_language)
        else:
            review(args.folder, args.target, args.task, args.blocklist,
                   source=args.source, ocr_language=args.ocr_language, review_language=args.review_language)
    except InputProblem as exc:
        parser.exit(2, f"{exc}\n")
    except (OSError, EOFError, ValueError, IndexError, KeyError, TypeError, RecursionError,
            RuntimeError, subprocess.SubprocessError, csv.Error):
        parser.exit(2, "Review failed. Check the batch and choose a new output file.\n")


if __name__ == "__main__":
    main()
