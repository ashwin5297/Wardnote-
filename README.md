# Wardnote

[![Synthetic release checks](https://github.com/ashwin5297/Wardnote-/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/ashwin5297/Wardnote-/actions/workflows/tests.yml)

De-identify clinical notes on your laptop, review flagged identifiers and export medication evidence or MedGemma training data. Wardnote supports Indian and international identifiers, FHIR R4 and HL7 v2.

[Download ZIP](https://github.com/ashwin5297/Wardnote-/archive/refs/heads/main.zip) · [Quick start](#quick-start) · [User guide](docs/user-guide.md) · [Hospital connectors](docs/regional-hims.md)

**Every imported note starts unreviewed.** After installation, you can review records and export files offline without a GPU, an AI subscription or an API key. Start with synthetic notes. Automated masking can miss identifying details, so [review the safeguards](#before-using-real-data) before using patient records.

![Wardnote showing a synthetic discharge summary with the patient name, hospital ID, dates and facility masked while the dose and clinical course remain visible](docs/wardnote-review.png)

## Quick start

Use Python 3.10 or newer on a laptop. [Download and extract the ZIP](https://github.com/ashwin5297/Wardnote-/archive/refs/heads/main.zip), then open a terminal in the folder containing `app.py`.

**Windows PowerShell**

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe check_offline.py
.\.venv\Scripts\python.exe app.py ui
```

**macOS or Linux**

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python check_offline.py
.venv/bin/python app.py ui
```

Open [http://127.0.0.1:8765](http://127.0.0.1:8765) on the same laptop. Start with the three synthetic examples. Keep the terminal open while you work. Press **Ctrl+C** to stop the server.

## Try a review

What if the patient’s hospital ID and the dose of a medicine are both `500`? Wardnote asks a reviewer to decide what the number means in context.

1. Choose **Import documents → Paste text**. Paste this synthetic note and click **Extract text**.

   ```text
   Name: Fiction Example
   UHID: 500
   The patient received metformin 500 mg for diabetes.
   No adverse reactions were reported.
   ```

2. Open **Resolve findings**. For the highlighted `500` next to `mg`, choose **Keep as a clinical value** and then **Apply decisions**. While a finding is unresolved, Wardnote blocks approval, copying, AI sharing and export for that record.
3. Select **AI training → Generate clinical notes** and choose **Compare & approve**. Read the private source alongside the proposed output. Check that Wardnote masked the hospital ID and kept the dose and the full sentence about adverse reactions.

   ```text
   Name: <PERSON>
   UHID: <UHID>
   The patient received metformin 500 mg for diabetes.
   No adverse reactions were reported.
   ```

4. If you spot a missed identifier, go back, use **Redact text** and repeat the comparison. Check unlabelled names, exact ages, occupations and rare stories as well as clinical facts. If unsure, leave the record unreviewed.
5. Confirm that you checked both texts, select **Approve record**, then **Export JSONL**. The built-in Copy button requires the same approval as export. Changing the redactions clears prior approvals.

## Choose an output

| Purpose | What you review | Download |
| --- | --- | --- |
| Pharma research | Complete quotations about medicines, dosing, indications, reported events, treatment changes and outcomes | CSV or JSON |
| Generate clinical notes | A writing instruction paired with the approved note | Conversational JSONL |
| Extract clinical facts | The approved note and selected quotations for symptoms, diagnoses, medications, investigations and follow-up | Conversational JSONL |
| Extract medication evidence | The approved note and selected quotations across six medication categories | Conversational JSONL |

Switching tasks requires separate approval. For a research example, import [two synthetic medication notes](examples/synthetic-pharma.jsonl) and choose **Pharma research → Compare & approve**. Complete the comparison, then choose **Review evidence**. For research, Copy and export include only approved quotations and their record and category information. Keep complete sentences, including any uncertainty about whether a drug caused an event.

Training files use a `conversations` array with `user` and `assistant` messages. Wardnote prepares the dataset. You supply the training framework and model. [Terminal review and JSONL format](docs/user-guide.md#try-it-with-the-synthetic-visits)

## Bring in hospital records

- **Files** — Import TXT, CSV, JSONL or PDFs with a text layer. PNG and JPEG scans require local Tesseract OCR. Review OCR for missing text and incorrect units. [Formats and limits](docs/user-guide.md#how-records-move-through-the-pipeline)
- **Hospital systems** — Map a CSV export, open supported HL7 v2 messages or FHIR R4 documents, or read from an authorized FHIR endpoint. Regional presets help you choose an import method. [Connector guide and examples](docs/regional-hims.md)
- **Local identifiers** — Wardnote checks for names, hospital IDs, contacts and dates, including patterns for Aadhaar, ABHA and PAN. Add hospital, village and ward names to a private [site blocklist](docs/user-guide.md#local-names-wards-and-languages).
- **Batch processing** — Use the terminal for [consistent aliases and shifted dates](docs/user-guide.md#consistent-aliases-and-dates), [PDF blackout](docs/user-guide.md#permanent-pdf-blackout) and [masked audit reports](docs/user-guide.md#audit-and-dataset-review). Review the rendered PDF separately. A missed name can remain visible.

## What leaves the laptop?

Local file review works offline. A live FHIR lookup sends a request to your configured hospital server. The server may log the patient or document ID.

**External AI is off by default.** Use **Review evidence** for local extraction. If your institution authorizes a destination, [enable it at startup](docs/user-guide.md#use-chatgpt-or-claude-for-clinical-extraction). After comparison and approval, **Share excerpts** lets you select complete passages, check the exact message and confirm the recipient. Nothing starts selected. Wardnote blocks whole-note sharing through this feature.

**Clearing the tab leaves other copies behind.** Protect clipboard history, downloads, terminal batches, backups and provider copies. Use private encrypted storage outside cloud sync. [Storage and cleanup](docs/user-guide.md#protect-local-copies)

## Before using real data

Automated checks can miss names, local spellings and rare combinations of clinical details. Treat source files, review folders and outputs as sensitive. Validate detection in each language and hospital template, review every release and obtain authorization for its specific use. Keep patient records, credentials and private blocklists out of GitHub, including issues and screenshots.

- [Indian legal and ethics notes](docs/india-governance.md) · [Regional privacy coverage](docs/regional-hims.md#regional-privacy-coverage)
- [Test the installation and 960 synthetic form layouts](docs/user-guide.md#run-the-tests) · [Check your own synthetic templates](docs/user-guide.md#test-local-templates) · [Version 0.9 changes](docs/release-0.9.md)

**Upgrading from 0.8.1 or earlier?** Prepare a fresh batch from the originals. Terminal review now requires `--source` with the original file or folder. [Try the synthetic example](docs/user-guide.md#try-it-with-the-synthetic-visits)

## License

Wardnote is licensed under [Apache 2.0](LICENSE). Dependencies have their own terms. Review [PyMuPDF licensing](https://pymupdf.readthedocs.io/en/latest/about.html#license-and-copyright) when planning a deployment.
