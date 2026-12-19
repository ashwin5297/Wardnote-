"""Prepare private review artifacts from one file or one directory."""
import argparse
import csv
import io
import os
import secrets
from pathlib import Path
import shutil
import subprocess

from src import hims, hl7, release
from src.json_input import read_json
from src.audit import Audit
from src.export_medgemma import quality_issue, write_row
from src.scrubber import (DEFAULT_BLOCKLIST, InputProblem, Scrubber, check_ocr_charts,
                          load_blocklist, local_analyzer, matching_terms)

EXTENSIONS = {".txt", ".csv", ".jsonl", ".json", ".hl7", ".pdf", ".png", ".jpg", ".jpeg"}
PREVIEWS = "unreviewed-pdfs"


def preview_path(folder, number):
    return folder / PREVIEWS / f"UNREVIEWED-{number:06}.pdf"


def records(path, ocr_language):
    """Stream terminal input directly from its existing source path."""
    yield from read_records(path, path.suffix.lower(), ocr_language)


def read_records(source, suffix, ocr_language, *, private_dir=None):
    """Parse a local Path or uploaded bytes without materializing a second source file."""
    uploaded = isinstance(source, bytes)
    if suffix not in EXTENSIONS:
        raise InputProblem("Unsupported document type.")
    if suffix == ".txt":
        yield {"text": source.decode("utf-8-sig") if uploaded else source.read_text(encoding="utf-8-sig")}
    elif suffix in {".json", ".hl7"}:
        with (io.BytesIO(source) if uploaded else source.open("rb")) as stream:
            raw = stream.read(hims.MAX_BYTES + 1)
        if suffix == ".json":
            yield hims.fhir_row(hims.fhir_json(raw))
        else:
            yield from hl7.rows(raw)
    elif suffix in {".csv", ".jsonl"}:
        with (io.StringIO(source.decode("utf-8-sig"), newline="") if uploaded
              else source.open(encoding="utf-8-sig", newline="")) as stream:
            if suffix == ".csv":
                reader = csv.DictReader(stream, strict=True)
                if not reader.fieldnames or "text" not in reader.fieldnames or len(set(reader.fieldnames)) != len(reader.fieldnames):
                    raise InputProblem("CSV requires unique headers and a text column.")
            else:
                reader = (read_json(line) for line in stream if line.strip())
            for row in reader:
                if (not isinstance(row, dict) or None in row or not isinstance(row.get("text"), str)
                        or (suffix == ".csv" and None in row.values())):
                    raise InputProblem("Invalid input row.")
                if suffix == ".jsonl" and row.get("status") == "unreviewed" and set(row) == {"status", "text"}:
                    raise InputProblem("Review files are not source records. Reimport the original input.")
                record = {k: row[k] for k in ("text", "patient_id", "patient_name") if k in row}
                # Only forward occupation values that already appear in the
                # clinical text. Never expose unrelated columns in the browser.
                jobs = [("OCCUPATION", value) for column, value in row.items()
                        if column.casefold() in ("occupation", "profession", "job_title", "job title")
                        and isinstance(value, str) and value.strip()]
                if jobs:
                    record["source_terms"] = matching_terms(row["text"], jobs)
                yield record
    elif suffix == ".pdf":
        import pymupdf
        with (pymupdf.open(stream=source, filetype="pdf") if uploaded else pymupdf.open(source)) as doc:
            if not doc.is_pdf or doc.needs_pass or not 1 <= len(doc) <= 250:
                raise InputProblem("Choose an unlocked PDF with 1–250 pages.")
            pages = [page.get_text() for page in doc]
            if any(not page.strip() for page in pages):
                raise InputProblem("PDF has an image-only page. Supply individual OCR images.")
            yield {"text": "\n".join(pages)}
    else:
        # Tesseract can also accept a list of filenames. Only pipe image payloads.
        if uploaded and not source.startswith(b"\x89PNG\r\n\x1a\n" if suffix == ".png" else b"\xff\xd8\xff"):
            raise InputProblem("Choose a valid PNG or JPEG scan.")
        env = None
        if private_dir is not None:
            root = str(private_dir.resolve())
            env = dict(os.environ, TMPDIR=root, TMP=root, TEMP=root)
        result = subprocess.run(["tesseract", "stdin" if uploaded else str(source.resolve()),
                                 "stdout", "-l", ocr_language],
                                input=source if uploaded else None, env=env,
                                capture_output=True, check=True, timeout=180)
        if b"Failed loading language" in getattr(result, "stderr", b""):
            raise InputProblem("Install all selected Tesseract language packs locally before importing.")
        if not result.stdout.strip():
            raise InputProblem("OCR returned no text. Check image quality and installed languages.")
        text = result.stdout.decode("utf-8")
        check_ocr_charts(text)
        yield {"text": text}


def prepare_record(row, scrubber, number, interactive):
    review = release.evaluate(row, scrubber)
    if review.questions and interactive:
        decisions = {}
        for q in review.questions:
            print(f"Row {number} · {q['kind']} · local source context")
            print(repr(q["before"] + "⟦" + q["value"] + "⟧" + q["after"]))
            prompt = ("Type MASK to remove this occupation or Enter to cancel: "
                      if q["kind"] == "OCCUPATION" else "Type MASK or CLINICAL to confirm this occurrence: ")
            choice = input(prompt).strip()
            if choice not in ("MASK", "CLINICAL"):
                raise InputProblem("Review cancelled. No batch saved.")
            decisions[q["id"]] = choice.lower()
        review = release.evaluate(row, scrubber, decisions=decisions)
    if review.residual:
        raise InputProblem(f"Row {number} has possible identifiers. Review locally or update the blocklist.")
    if review.blocked:
        raise InputProblem(f"Row {number} needs a decision. Run prepare with --resolve in a private terminal.")
    return review


def input_files(source):
    files = sorted(source.iterdir()) if source.is_dir() else [source]
    if not files or any(not p.is_file() or p.suffix.lower() not in EXTENSIONS for p in files):
        raise InputProblem("Supply supported files only.")
    return files


def original_records(source, language, blackout):
    for path in input_files(source):
        if blackout and path.suffix.lower() == ".pdf":
            from src.pdf_redactor import source_text
            yield {"text": source_text(path)}
        else:
            yield from records(path, language)


def run(args):
    places = load_blocklist(args.blocklist)
    analyzer = local_analyzer(args.spacy_model, places) if args.spacy_model else None
    key = args.key_file.read_bytes() if args.key_file else None
    scrubber = Scrubber(places, key, args.surrogates, args.shift_dates, analyzer)
    files = input_files(args.input)
    print("Private staging only. Use encrypted storage outside cloud sync. "
          "Unreviewed text, audit files and any PDFs remain until you remove them.")
    if args.redact_pdf:
        print("UNREVIEWED PDF previews only. Do not release them. Later text edits and approvals "
              "do not change the PDF. Keep the entire staging directory private.")
    args.output.mkdir(mode=0o700, parents=True, exist_ok=False)
    audit = Audit()
    try:
        with (args.output / "candidates.jsonl").open("x", encoding="utf-8") as out:
            for path in files:
                if path.suffix.lower() == ".pdf" and args.redact_pdf:
                    from src.pdf_redactor import write_preview
                    number = audit.rows["seen"] + 1
                    preview = preview_path(args.output, number)
                    preview.parent.mkdir(mode=0o700, exist_ok=True)
                    raw, review = write_preview(path, preview,
                                                lambda row: prepare_record(row, scrubber, number, args.resolve))
                    preview.chmod(0o600)
                    save(args.output, out, audit, {"text": raw}, review, blackout=True)
                else:
                    for row in records(path, args.ocr_language):
                        review = prepare_record(row, scrubber, audit.rows["seen"] + 1, args.resolve)
                        save(args.output, out, audit, row, review)
        if not audit.rows["seen"]:
            raise InputProblem("No clinical records found.")
        audit.write(args.output / "deid_audit_report.json")
        for artifact in args.output.iterdir():
            if artifact.is_file():
                artifact.chmod(0o600)
    except BaseException:
        shutil.rmtree(args.output)
        raise


def save(folder, out, audit, row, review, blackout=False):
    raw = row["text"]
    clean, hits = review.clean, review.hits
    audit.rows["seen"] += 1
    number = audit.rows["seen"]
    audit.record(number, raw, hits)
    reason = quality_issue(raw) or quality_issue(clean)
    if reason:
        audit.rows["skipped_" + reason] += 1
        if blackout:
            preview_path(folder, number).unlink(missing_ok=True)
        return
    (folder / f"review-{number:06}.txt").write_text(clean.strip() + "\n", encoding="utf-8")
    write_row(out, release.unreviewed(clean))
    ranges = review.trimmed_ranges()
    salt = secrets.token_hex(16)
    audit.verified_rows.append(dict(row=number, ranges=ranges,
                                    salt=salt, source_digest=release.source_digest(row, salt),
                                    pdf_preview="unreviewed" if blackout else None,
                                    fingerprint=release.fingerprint(clean.strip(), ranges),
                                    decisions=[q["decision"] for q in review.questions]))
    audit.rows["candidates"] += 1


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path, help="new private directory")
    parser.add_argument("--surrogates", action="store_true")
    parser.add_argument("--shift-dates", action="store_true")
    parser.add_argument("--redact-pdf", action="store_true",
                        help="create private UNREVIEWED blackout previews only, excluded from release")
    parser.add_argument("--resolve", action="store_true", help="resolve ambiguous spans in this private terminal")
    parser.add_argument("--key-file", type=Path)
    parser.add_argument("--spacy-model", help="installed English spaCy model for Presidio")
    parser.add_argument("--blocklist", type=Path, default=DEFAULT_BLOCKLIST)
    parser.add_argument("--ocr-language", default="eng")
    args = parser.parse_args(argv)
    try:
        run(args)
    except InputProblem as problem:
        parser.exit(2, f"{problem}\n")
    except FileExistsError:
        parser.exit(2, "Output already exists. Choose a fresh directory.\n")
    except (ValueError, OSError, RuntimeError, subprocess.SubprocessError, ImportError, csv.Error, EOFError):
        parser.exit(2, "Batch failed. Check input format, keys, supported PDF content and local dependencies.\n")
    print("Unreviewed files prepared. Compare against the original input with review --source before export.")


if __name__ == "__main__":
    main()
