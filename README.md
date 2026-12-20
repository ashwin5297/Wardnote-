# Wardnote · Offline clinical note de-identification

**[English](docs/languages/en.md) · [中文（简体）](docs/languages/zh.md) · [हिन्दी](docs/languages/hi.md) · [Español](docs/languages/es.md) · [العربية](docs/languages/ar.md) · [Français](docs/languages/fr.md) · [বাংলা](docs/languages/bn.md) · [Português](docs/languages/pt.md) · [Bahasa Indonesia](docs/languages/id.md) · [اردو](docs/languages/ur.md)**

Wardnote helps healthcare teams find and redact protected health information (PHI) in clinical notes on a laptop. Compare the source with the proposed text, then export approved medication evidence for research or conversational JSONL for MedGemma training.

**[Download ZIP](https://github.com/ashwin5297/Wardnote-/archive/refs/heads/main.zip)** · [Install on your laptop](#quick-start) · [Try a synthetic note](#try-a-review) · [User guide](docs/user-guide.md) · [Developer setup](#develop-wardnote) · [Contributing](CONTRIBUTING.md)

[![Wardnote before and after review. A fictional patient name and hospital number 500 are masked. Metformin 500 mg remains.](docs/images/wardnote-demo.png)](#try-a-review)

**Why does one 500 disappear?** The first identifies the patient. The second is a dose. Wardnote pauses for a reviewer to confirm the dose before the record can be approved. A rare job and a nearby landmark can still identify someone. [See the final review in ten languages](#illustrated-guides).

[![Synthetic release checks](https://github.com/ashwin5297/Wardnote-/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/ashwin5297/Wardnote-/actions/workflows/tests.yml) · [Python 3.10+](#quick-start) · [Apache 2.0](LICENSE) · [Version 0.11.0](docs/clinical-workflows.md) · [Cite Wardnote](CITATION.cff)

**PDF safety update** · Wardnote reads PDF uploads in memory. Approval covers the reviewed text only. [Blackout previews](docs/user-guide.md#permanent-pdf-blackout) can still show details removed during final review. Keep them private and out of every release.

**Review offline after setup.** No GPU, API key or paid AI subscription is required. Every record starts unreviewed. Automated detection can miss identifiers. [Check the safeguards](#before-using-real-data) before working with patient records.

## Find your workflow

- **Clinical teams** can [try ten local workflows](docs/clinical-workflows.md) to review pending results, handovers, medicines, observations, consults, specimen checks, discharge and infection precautions.
- **Hospitals and health informatics teams** can [import electronic health records](docs/regional-hims.md) from supported FHIR R4 documents, HL7 v2 messages and CSV exports, or review notes from PDFs and scanned images.
- **Teams in India** can check for Aadhaar, ABHA, PAN and hospital identifiers, then [test local names, scripts and ward templates](docs/user-guide.md#test-local-templates). [Try fictional Hindi, Marathi and mixed-script scans](docs/user-guide.md#try-the-ocr-examples).
- **Pharmaceutical researchers** can [review medication evidence](docs/clinical-examples.md#medication-evidence) with the original wording about doses, adverse events and uncertainty.
- **Clinical NLP and medical AI teams** can [prepare conversational JSONL](docs/clinical-examples.md#medgemma-training-example) for note generation or clinical information extraction.

## Quick start

Use Python 3.10 or newer on a laptop. [Download and extract the ZIP](https://github.com/ashwin5297/Wardnote-/archive/refs/heads/main.zip), then open a terminal in the folder containing `app.py`.

**Windows PowerShell**

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe check_offline.py
.\.venv\Scripts\python.exe app.py ui --hospital-mode
```

**macOS or Linux**

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python check_offline.py
.venv/bin/python app.py ui --hospital-mode
```

Open [http://127.0.0.1:8765](http://127.0.0.1:8765) on the same laptop. Start with the three synthetic examples. Keep the terminal open while you work. Press **Ctrl+C** to stop the server.

**Check the Hospital mode banner.** The commands above disable external AI and built-in copying. Choose an encrypted download folder outside cloud sync. [Hospital mode and protected downloads](docs/user-guide.md#hospital-mode)

**Choose a final review language.** English, Mandarin Chinese (Simplified), Hindi, Spanish, Modern Standard Arabic, French, Bengali, Portuguese, Indonesian and Urdu are available for the risk checks, replacement choices and approval statements. The note stays in the source language unless you change a phrase. [Language settings and offline OCR](docs/user-guide.md#choose-a-language) · [Ten synthetic forms](examples/synthetic-languages.jsonl)

## Clinical workflows

Open **Clinical workflows** and choose **Priority review** in the fictional example. The corrected lab report needs its own reviewer, next action and due time. See [how to try all ten workflows](docs/clinical-workflows.md).

[![Wardnote’s synthetic shift workspace showing an amended report and a pending culture with links to the original lines.](docs/images/clinical-workflows.png)](docs/clinical-workflows.md)

**Private, session-only worksheet.** Staff see original source text. Keep the hospital system current. Refreshing or closing the tab discards the work. Wardnote does not monitor patients, deliver alerts, place orders, update charts or send handovers. Use hospital escalation procedures immediately for urgent concerns. The workflow tab is in English. Test with fictional records before evaluating any clinical use.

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

4. Under **Could this still identify someone?**, check exact ages and dates, small places, rare jobs or diagnoses, and distinctive events. Read across sentences. Select a revealing phrase in the proposed output, choose a redaction or broader description and click **Apply change**.
5. Every edit clears prior approvals for all tasks. Compare the latest version, complete the four checks and confirm your authorization. Select **Approve record**, then **Export JSONL**. If unsure, leave the record unreviewed.

**A nearby landmark can still identify someone.** In the first [synthetic hospital example](examples/synthetic-hospital.jsonl), the age and job are masked but the ferry stop still gives away a small community. [See how to generalize that phrase](docs/user-guide.md#review-combinations-of-details) while keeping the dose and 48-hour follow-up.

## Illustrated guides

Each guide includes setup steps, a fictional note you can paste into Wardnote, and a screenshot in that language. In the example below, the patient’s job has been removed. The route to the ferry is still visible. The reviewer has selected it for redaction.

[![English final comparison screen. The route to the ferry is selected for removal. The 500 mg dose, absence of vomiting and 48-hour follow-up remain visible.](docs/images/review-en.png)](docs/languages/en.md)

| Open a walkthrough | What to check |
| --- | --- |
| [English](docs/languages/en.md) | Remove the ferry route and keep the 48-hour follow-up. |
| [中文（简体）](docs/languages/zh.md) | 遮盖渡口信息，保留药物剂量和复诊时间。 |
| [हिन्दी](docs/languages/hi.md) | गाँव के पुल का ज़िक्र हटाएँ और दवा की खुराक बचाएँ। |
| [Español](docs/languages/es.md) | Oculte el puente de la aldea y conserve la dosis. |
| [العربية](docs/languages/ar.md) | احجب وصف جسر القرية واحتفظ بالجرعة وموعد المراجعة. |
| [Français](docs/languages/fr.md) | Masquez le pont du hameau et gardez le délai de suivi. |
| [বাংলা](docs/languages/bn.md) | গ্রামের সেতুর উল্লেখ সরিয়ে ওষুধের মাত্রা ঠিক রাখুন। |
| [Português](docs/languages/pt.md) | Oculte a ponte e mantenha o retorno em 48 horas. |
| [Bahasa Indonesia](docs/languages/id.md) | Samarkan rute desa dan pertahankan dosis obat. |
| [اردو](docs/languages/ur.md) | گاؤں کے پل کا ذکر ہٹائیں اور دوا کی خوراک برقرار رکھیں۔ |

The review language changes the privacy questions, choices and confirmations. Some menus and errors remain in English. Wardnote does not translate the clinical note. [Language settings and Tesseract OCR packs](docs/user-guide.md#choose-a-language)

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
- **Batch processing** — Use the terminal for [consistent aliases and shifted dates](docs/user-guide.md#consistent-aliases-and-dates), [private PDF previews](docs/user-guide.md#permanent-pdf-blackout) and [masked audit reports](docs/user-guide.md#audit-and-dataset-review). Keep exports outside the staging folder.

## What leaves the laptop?

Local file review works offline. A live FHIR lookup sends a request to your configured hospital server. The server may log the patient or document ID.

**External AI is off by default.** Hospital mode rejects all external AI options. Use **Review evidence** for local extraction. If your institution authorizes a destination, [enable it at startup](docs/user-guide.md#use-chatgpt-or-claude-for-clinical-extraction). After comparison and approval, **Share excerpts** lets you select complete passages, check the exact message and confirm the recipient. Nothing starts selected. Wardnote blocks whole-note sharing through this feature.

**Reduce local copies.** Hospital mode disables the built-in Copy button. In standard mode, `python app.py ui --no-clipboard` disables built-in copying and manual chat sharing. [Direct terminal review](docs/user-guide.md#review-without-a-staging-batch) skips unreviewed batch files.

**Clearing the tab leaves other copies behind.** Protect clipboard history, downloads, terminal batches, backups and provider copies. Use private encrypted storage outside cloud sync. [Storage and cleanup](docs/user-guide.md#protect-local-copies)

## Before using real data

Automated checks can miss names, local spellings and rare combinations of clinical details. Treat source files, review folders and outputs as sensitive. Validate detection in each language and hospital template, review every release and obtain authorization for its specific use. Keep patient records, credentials and private blocklists out of GitHub, including issues and screenshots.

- [Indian legal and ethics notes](docs/india-governance.md) · [Regional privacy coverage](docs/regional-hims.md#regional-privacy-coverage)
- [Test the installation and 960 synthetic form layouts](docs/user-guide.md#run-the-tests) · [Check your own synthetic templates](docs/user-guide.md#test-local-templates) · [PDF safety update](docs/release-0.10.2.md)

**Upgrading from 0.10.1 or earlier?** Treat all earlier blackout PDFs as unreviewed. Check for temporary upload files after any interrupted session and follow your hospital’s retention policy. Reimport originals into a fresh batch and supply `--source` during review. [Try the synthetic example](docs/user-guide.md#try-it-with-the-synthetic-visits)

## Develop Wardnote

Wardnote is a Python application with a local, single-laptop HTTP interface. It needs no GPU or hosted service to run; browser assets and fonts are included in `src/web`.

```sh
git clone https://github.com/ashwin5297/Wardnote-.git
cd Wardnote-
python3 -m venv .venv
. .venv/bin/activate
python -m pip install ".[test,ner]" playwright
python -m playwright install chromium
python check_offline.py
python app.py ui --hospital-mode
```

Open `http://127.0.0.1:8765`. Use only the bundled synthetic records while developing.

| Area | Entry points |
| --- | --- |
| CLI and batch review | `app.py`, `batch_scrub.py` |
| Local HTTP server and browser API | `src/ui.py` |
| Interface, styles and browser behavior | `src/web/index.html`, `src/web/style.css`, `src/web/*.js` |
| Detection, redaction and decisions | `src/scrubber.py`, `src/final_review.py`, `src/audit.py` |
| EHR and document imports | `src/hims.py`, `src/fhir_client.py`, `src/hl7.py`, `src/json_input.py` |
| Exports and evidence | `src/evidence.py`, `src/export_medgemma.py` |
| Synthetic fixtures and test coverage | `examples/`, `tests/`, `check_offline.py`, `check_forms.py` |

Run the complete local validation suite before opening a change:

```sh
python -m pip check
python check_offline.py
python check_forms.py
python check_forms.py --site-cases examples/synthetic-site.jsonl
python check_forms.py --site-cases examples/synthetic-hospital.jsonl
python check_forms.py --site-cases examples/synthetic-languages.jsonl
python -m pytest -q -ra
```

Install local Tesseract language packs (`eng`, `hin`, `mar`) and a small spaCy model when changing OCR or NER behavior. Keep all real patient data out of fixtures, screenshots, logs and issue reports. See [CONTRIBUTING.md](CONTRIBUTING.md) for the change workflow and [the test guide](docs/user-guide.md#run-the-tests) for coverage details.

## Share Wardnote or contribute

**Related GitHub topics** · [Health care](https://github.com/topics/healthcare) · [Patient privacy](https://github.com/topics/patient-privacy) · [Clinical NLP](https://github.com/topics/clinical-nlp) · [De-identification](https://github.com/topics/de-identification) · [FHIR](https://github.com/topics/fhir) · [HL7](https://github.com/topics/hl7) · [MedGemma](https://github.com/topics/medgemma)

Share a link to a [guide in your colleague’s language](#illustrated-guides), the [overview image](docs/wardnote-social.png) or [two worked examples of medication evidence and MedGemma output](docs/clinical-examples.md). All examples use invented records.

Does your hospital use a different form layout or language? [Report a missed identifier or an incorrect redaction](https://github.com/ashwin5297/Wardnote-/issues/new) using a fully invented example. Include the language, what should be masked and which clinical details should remain. [Sample test cases](examples/synthetic-site.jsonl) show how to describe both. Never post patient data, hospital screenshots or credentials.

## License

Wardnote is licensed under [Apache 2.0](LICENSE). Dependencies have their own terms. Review [PyMuPDF licensing](https://pymupdf.readthedocs.io/en/latest/about.html#license-and-copyright) when planning a deployment.
