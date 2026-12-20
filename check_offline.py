"""Run from the source checkout with only the core dependencies installed."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory


class CheckFailed(RuntimeError):
    """A fixed diagnostic that contains no input data."""


def require(condition, label):
    if not condition:
        raise CheckFailed(label)
    print("PASS", label)


def main():
    # Run in this short-lived process only. This watches Python's socket
    # operations, not other programs, external OCR or the operating system.
    attempted = []

    def offline(event, args):
        if event in {"socket.connect", "socket.getaddrinfo", "socket.sendto", "socket.gethostbyname"}:
            attempted.append(event)
            raise CheckFailed("An outbound network operation was attempted")

    sys.addaudithook(offline)
    import pymupdf
    from src.export_medgemma import reviewed_output
    import batch_scrub
    from src import ai, evidence, release
    from src.scrubber import DEFAULT_BLOCKLIST, Scrubber, load_blocklist
    from src.ui import ASSETS, inspect_record, revised_record

    require(all(name in ASSETS for name in ("/index.html", "/workspace.js", "/style.css", "/comparison.js",
                                           "/evidence.js", "/redactions.js", "/clinical.js", "/workflows.js",
                                           "/workflows.css", "/fonts/dm-sans-400.ttf"))
            and DEFAULT_BLOCKLIST.is_file(), "Local review interface and site terms are available")
    scrubber = Scrubber(load_blocklist(DEFAULT_BLOCKLIST))
    drug = "The patient took metformin 500 mg for diabetes."
    denial = "No adverse reactions were reported."
    example = {"text": "Name: Fiction, Jamie\nDOB: 03-Feb-1990\nUHID: 500\n" + drug + " " + denial}
    wrapped = inspect_record(
        {"text": "Name:\nsynthetic person\nDOB:\n19900420\nDrug name: metformin\n" + drug}, scrubber)
    require(wrapped["candidate"] and "synthetic person" not in wrapped["clean"]
            and "19900420" not in wrapped["clean"] and "Drug name: metformin" in wrapped["clean"]
            and drug in wrapped["clean"], "Wrapped identifiers masked and drug fields preserved")
    row = inspect_record(example, scrubber)
    require(row["blocked"] and not row["candidate"] and len(row["questions"]) == 1,
            "Ambiguous chart number and dose block export")
    choices = {row["questions"][0]["id"]: "clinical"}
    row = revised_record({**example, "manual_terms": [], "decisions": choices}, scrubber)
    note = row["clean"]
    require(row["candidate"] and drug in note and all(value not in note for value in
            ("Fiction", "Jamie", "1990", "UHID: 500")), "Clinical value retained and identifying fields removed")
    selected = [i for i, passage in enumerate(evidence.passages(note)) if drug in passage]
    excerpt, ranges = ai.excerpts(note, selected, row["ranges"])
    preview = ai.check(excerpt, [["UHID", "500"]], scrubber, b"synthetic", "pharma", exempt=ranges)
    require("preview" in preview and "ticket" in preview and drug in preview["preview"]
            and denial not in preview["preview"] and "UHID" not in preview["note"]
            and "preview" not in ai.check(excerpt + " demo@example.invalid", [], scrubber, b"synthetic"),
            "Local preview restricts text to selected passages and blocks a new contact")
    facts = evidence.suggest(note, "pharma")
    require(facts["reported_events"] == [denial], "Medication evidence preserves a denial")
    private = {"text": "A 94-year-old woman is the only lighthouse keeper in her village. " + drug}
    review = inspect_record(private, scrubber)
    age = {q["id"]: "mask" for q in review["questions"] if q["kind"] == "AGE"}
    partial = inspect_record(private, scrubber, decisions=age)
    require(age and partial["blocked"] and "keeper" not in partial["clean"] and drug in partial["clean"],
            "Masking an age leaves the occupation masked and still awaiting review")
    decisions = {q["id"]: "mask" for q in review["questions"]}
    masked = inspect_record(private, scrubber, decisions=decisions)
    phrase = "her village"
    edit = dict(start=masked["clean"].index(phrase), text=phrase, action="area")
    changed = revised_record({**private, "manual_terms": [], "decisions": decisions, "edits": [edit]}, scrubber)
    require(changed["candidate"] and changed["status"] == "unreviewed" and "village" not in changed["clean"]
            and "a local area" in changed["clean"] and drug in changed["clean"],
            "Local final review generalizes the place and preserves the dose")
    with TemporaryDirectory(prefix="wardnote-check-") as folder:
        work = Path(folder)
        report = work / "synthetic.pdf"
        with pymupdf.open() as doc:
            page = doc.new_page()
            page.insert_text((40, 50), "Name: Fiction, Jamie")
            page.insert_text((40, 80), drug + " " + denial)
            rect = page.search_for("Fiction, Jamie")[0]
            doc.save(report)
        output = work / "review"
        batch_scrub.main([str(report), str(output), "--redact-pdf"])
        with pymupdf.open(output / "unreviewed-pdfs/UNREVIEWED-000001.pdf") as pdf:
            require(not list(output.glob("*.pdf")) and "UNREVIEWED" in pdf.metadata["title"]
                    and release.read_manifest(output)[0]["pdf_preview"] == "unreviewed",
                    "Private PDF preview is separate and excluded from text approval")
            pixels = pdf[0].get_pixmap(clip=rect + (2, 2, -2, -2)).samples
            require(not pdf[0].get_text() and pixels and max(pixels) < 20,
                    "PDF blackout covers the synthetic name and removes selectable text")
        staged = json.loads((output / "candidates.jsonl").read_bytes())
        require(staged["status"] == "unreviewed" and "conversations" not in staged, "Staged text requires review")
        assistant = staged["text"]
        verified, = release.read_manifest(output)
        require(drug in assistant and "Jamie" not in assistant and
                verified["fingerprint"] == release.fingerprint(assistant, verified["ranges"]),
                "Unreviewed text matches its audit")
        exported = reviewed_output(assistant, "pharma", evidence.suggest(assistant, "pharma"), scrubber)
        require(denial in exported["csv"] and "Jamie" not in exported["csv"], "Research CSV checked locally")
    from src import benchmark
    schema = json.loads((benchmark.DATA / "schema.json").read_bytes())
    cases = benchmark.load_cases(benchmark.DATA / "cases.jsonl", schema)
    scores = benchmark.run(cases, schema, bundled=True)
    require(scores == json.loads((benchmark.DATA / "expected.json").read_bytes()),
            "Synthetic benchmark matches the bundled scores offline")
    require(not attempted, "No outbound Python socket operations detected in this check")


if __name__ == "__main__":
    try:
        main()
    except CheckFailed as error:
        sys.exit(f"FAILED {error}")
    except (ImportError, SyntaxError):
        sys.exit("Check failed. Install or reinstall the packages in requirements.txt and check your source files.")
    except (OSError, RuntimeError, ValueError, KeyError, IndexError) as error:
        sys.exit(f"Local verification failed ({type(error).__name__}). Check installation and site terms.")
