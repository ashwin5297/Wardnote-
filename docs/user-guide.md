# Wardnote user guide

[Quick start](../README.md#quick-start) · [Browser review](#open-the-wardnote-review-interface) · [Terminal review](#try-it-with-the-synthetic-visits) · [File formats](#how-records-move-through-the-pipeline) · [Audit reports](#audit-and-dataset-review)

Run the commands in this guide from the project root, the folder containing `app.py`. Use Python 3.10 or newer. The examples assume an active virtual environment. If you followed the [quick start](../README.md#quick-start) without activating one, replace `python` with `.venv/bin/python` on macOS or Linux, or `.\.venv\Scripts\python.exe` on Windows.

**Upgrading to 0.8.1** — Import the original records again locally, including batches prepared with 0.8.0. Use a new staging folder and review each record again. Earlier batches lack the latest checks and cannot be exported. Check older downloads, shared prompts and training datasets separately. See the [audit and verification report](release-0.8.1.md).

## Open the Wardnote review interface

Install the dependencies, check the local workflow and start the server.

```sh
python -m pip install -r requirements.txt
python check_offline.py
python app.py ui
```

Run `python check_offline.py` from the extracted folder after installation. It uses built-in synthetic text and a temporary PDF. It checks clinical decisions, local preview, research and training outputs, PDF blackout and outbound Python socket attempts. The check needs no login, API key, browser or patient records. It exits with an error if a check fails. A successful run does not verify the browser, live hospital systems, optional OCR, local NER or other applications on your laptop.

For a broader local test, run `python check_forms.py`. It checks 960 synthetic form layouts for exposed names and IDs, missing medication details and lost denials in the cleaned text, training candidate and AI preview. It runs without an AI account or hospital connection.

Open **http://127.0.0.1:8765** in your browser. To choose a different local port, use `python app.py ui --port 8766`. The server binds to this laptop's loopback interface. All interface assets, including fonts, are bundled.

![Wardnote reviewing a synthetic discharge summary](wardnote-review.png)

- Select one of the three synthetic examples, choose **Import documents**, or paste a note. The first successful import replaces the examples. Each CSV/JSONL row is a separate reviewable record.
- Switch between **De-identified** and **Source text** to inspect the extracted narrative and highlighted spans. Choose **Fields** to see a table of detected entity types and source values. Both source views display original identifiers. **Audit report** lists masked low-confidence findings for the session.
- Check each record for missed identifiers before choosing **Approve record**. Select a missed name or other identifier and choose **Redact text**, or type the literal there. Preview all matching occurrences in the record, then choose **Apply to record**. Use **Source text** to select a phrase spanning an automated mask. Applying or undoing a mask clears all approvals and selected evidence for that record and reruns the quality check. Earlier downloads or chat messages require separate handling.
- Imported records and approvals are held in this tab's memory. Clear the session or refresh to discard them. Each extraction uses a temporary local file that is cleaned up after the request. Close the server with Ctrl+C. Keep downloaded files in the hospital's protected storage.

The interface uses tag redaction. You can launch it with `--spacy-model en_core_web_sm`, `--blocklist PATH`, or `--ocr-language eng+hin` after installing the corresponding local models or language packs. Images require Tesseract. Use the batch command for keyed aliases, shifted dates and PDF blackout. Browser import accepts up to 12 MiB per file, 250 records and one million extracted text characters per file.

## Resolve a blocked record

A chart number can also appear as a dose or lab value. The review desk marks an unresolved record **Blocked** and disables the built-in copy, approval, AI and export actions for that record. Other eligible records remain available.

1. Open **Resolve findings** in a private setting. The highlighted text and nearby words come from the original record.
2. Choose **Mask as private** or **Keep as a clinical value** for each highlighted occurrence. When uncertain, leave it blocked and obtain a clinical review.
3. Choose **Apply decisions**, compare the result with the source, then approve separately for the intended purpose. Changing a decision clears all approvals. Adding or undoing a manual mask also resets prior decisions.
4. If the second scan still sees a possible identifier, use **Redact text** or reimport with an updated site blocklist. Only ambiguous values offer a clinical exception. The exception applies to the exact reviewed text. Editing the AI draft triggers a fresh check.

The local interface necessarily displays source identifiers during review. Keep it away from screen sharing and unapproved browser extensions. Wardnote cannot control operating system screenshots, browser selection or external clipboard tools.

## Choose what to extract

Each record needs separate approval for each task. Select the authorized purpose **before** approving. The export bar counts records ready for the active task. The downloaded session audit lists reviewed and export-ready tasks by row number, plus counts of manual masks and masked low-confidence context.

| Purpose | Task or format | What the file contains |
| --- | --- | --- |
| Pharma research | CSV or JSON | Selected quotations on medication use, dose, route and schedule, indications, reported events and tolerability, treatment changes and adherence, and documented outcomes. |
| AI training | Generate clinical notes | A fixed writing instruction and the full approved de-identified note as the assistant answer. This is the default. |
| AI training | Extract clinical facts | The full approved de-identified note and instructions paired with reviewed quotations for symptoms, diagnoses, medications, investigations and follow-up. |
| AI training | Extract medication evidence | The full approved de-identified note and instructions paired with reviewed quotations using the six pharma fields. |

**Try pharma research locally**

1. Choose **Pharma research** and open the synthetic discharge summary, or import [two synthetic medication notes](../examples/synthetic-pharma.jsonl).
2. Inspect the de-identified note. Choose **Approve record → Review evidence**. Check each suggested quotation against the note. Select only the passages needed for the authorized purpose. To supply a missing passage, choose its category and paste an exact, complete sentence or field under **Add a quotation**.
3. Choose **Approve for research**. Download **CSV** for one row per quotation (`record,field,evidence`) or **JSON** for an array grouped by record. The record number is the position in the review queue. The export omits the full note as a separate field, original filename and patient lookup columns. CSV prefixes formula-like cells with an apostrophe. JSON preserves the original selected text.
4. To create supervised examples separately, switch to **AI training**, choose an extraction task and repeat review. Use **Approve for training → Export JSONL**. Each assistant message contains the verified field lists as a JSON string. An empty list means no passage was selected for the field. Check completeness before training.

**Interpret evidence carefully.** Local suggestions use English keywords and dose patterns. They can miss medicines or select irrelevant passages. Preserve denials such as “No adverse reactions were reported” and statements of uncertainty. A single quotation can appear in multiple fields. Counts of quotations cannot measure patient incidence, causality or efficacy. A reviewer must check the surrounding context, the link to the drug and the local language. This workflow does not file pharmacovigilance reports.

Extraction requires a quality-eligible note of up to 40,000 characters and at least one selected quotation. The app checks the outgoing passages for identifiers and checks the full note for extraction training. A quote can itself contain identifying details. Confirm hospital authorization for the specific purpose, recipient and retention period before release. Export saves a local file. Wardnote never sends it to a pharmaceutical company.

## Choose a region and import from a hospital system

Choose **Import documents → Choose a system**. Select **Worldwide**, any of the six WHO regions, or **India**. Choose the system running at your hospital. Each preset offers a starting import method. The regional guide records where each system is used, the year and scope of the evidence, and the supported connection method. [Regional systems and connector guide](regional-hims.md)

- **Try a local hospital export.** Choose **India → e-Hospital@NIC / ABDM** and open `examples/synthetic-document.json`. To try CSV mapping, choose **Americas → MV / SOUL MV**, open `examples/synthetic-hims.csv` and select `progress_note` for text, `chart_no` for patient ID and `patient` for name. Both imports enter the review queue.
- **Import an HL7 v2 report.** Pick **Open an HL7 v2 message file** and try `examples/synthetic.hl7`. The importer creates one record per supported message. The same file works with `python app.py prepare examples/synthetic.hl7 demo-hl7-review`.
- **Read a live clinical note.** Start with `python app.py ui --fhir-base https://ehr.example.org/fhir/r4`, replacing the example with the authorized hospital base. Set `WARDNOTE_FHIR_TOKEN` in the local process environment if required. Select **Read from a FHIR R4 endpoint → Check endpoint**. Enter a resource ID or, where supported, choose **Find by → Patient ID**, supply one FHIR patient logical ID and select a record. Wardnote checks the subject again before importing the chosen report. The connector uses read-only requests. No AI service is involved in hospital import.
- **Review for the local population.** The region filters hospital systems. The shared detector includes Indian and selected international form identifiers. Add the hospital’s own terms and verify recall for the languages, identifiers and populations in scope. This release has been tested against a synthetic FHIR service and local exports.

## Use ChatGPT or Claude for clinical extraction

Start with a synthetic example. Choose **Approve record → AI extraction**. Wardnote makes an editable copy of the tagged note and checks it locally. The screen lists the original redaction counts and flags remaining matches. Apply the suggested redactions or edit the note, then recheck. Editing invalidates the previous preview. AI draft edits apply only to that message. To correct the training record as well, return to **Redact text** on the review desk.

**With ChatGPT Plus or Claude Pro**, choose the existing-chat destination, read the **exact message**, confirm that sharing it with the selected service is authorized, and copy it into a new chat. Send only this message. Paste the JSON reply into Wardnote to check the quoted evidence and view or download the clinical fields. No API key is needed. Copying a message places it on the system clipboard. The session audit records successful clipboard copies and API attempts or validated receipts, with the destination, time, and a fingerprint of the preview. The user sends the copied message in chat. Wardnote cannot inspect other attachments, chat history or the provider's copy.

**Both extraction skills are included.** The AI dialog offers `wardnote-pharma.zip` for pharma research and medication extraction, or `wardnote-extract.zip` for the two other tasks. Each archive contains a single SKILL.md instruction file. In Claude, open Plugins → Add → Upload plugin, or Customize → Skills → Upload a skill if using the older menu. In eligible ChatGPT workspaces, use Plugins → Skills → Add → Upload. Personal Plus users can use the complete prompt in a regular chat regardless of skill availability. [Claude skill installation](https://support.claude.com/en/articles/12512180-using-skills-in-claude) · [ChatGPT skill availability](https://help.openai.com/en/articles/20001066-skills-in-chatgpt)

**What leaves the laptop.** The reviewed prompt contains the fixed extraction instructions and one reviewed note. Wardnote scans a separate normalized copy to preserve the displayed units, fractions and exponents. The original file, filename, PDF metadata, other table columns, patient lookup fields, audit snippets and other records are excluded. Detection covers known source identifiers and name components, the site blocklist, enabled NER, common contact and ID formats, dates, and labelled family or location details. Review for people, places, and distinctive clinical histories that can identify someone in combination. A clear scan establishes only that the configured checks found no matches. Hospital authorization to train locally and authorization to share with a particular external account are separate decisions. Use a hospital-approved account and verify its data controls and retention terms.

**Optional direct provider API.** Configure either `OPENAI_API_KEY` and `WARDNOTE_OPENAI_MODEL`, or `ANTHROPIC_API_KEY` and `WARDNOTE_ANTHROPIC_MODEL`, in the local process environment. Set the model to an ID available to your API account. Restart with `python app.py ui --enable-ai-api`. The destination menu shows each configured provider and model. Confirm and click **Send preview** for one request. The browser never receives a provider key. Credentials for the selected provider and model parameters accompany the approved message over HTTPS. OpenAI requests set `store: false`. Provider retention policies still apply. The default launch leaves both API routes disabled even if keys exist. API billing is separate from a chat subscription. [OpenAI billing](https://help.openai.com/en/articles/9039756-billing-settings-in-chatgpt-vs-platform) · [Anthropic billing](https://support.claude.com/en/articles/9876003)

**Privacy boundary for pharma.** Optional AI extraction shares the entire reviewed preview, which can be much longer than the passages selected for research. Use **Review evidence** alone to stay offline. The local validator rejects malformed responses and clipped quotations. Use complete verbatim sentences or field lines, retaining line wraps, denials, headings and qualifications. When the app groups lines together, keep the whole passage. Review the original context before selecting it. Only quotations also present in the approved record can proceed to evidence review. In note-generation mode the clinical extraction JSON downloads separately. It does not change the training example.

## Try it with the synthetic visits

If you followed the quick start, reuse the same environment. Otherwise, open a terminal in the project root and create a virtual environment.

```sh
python -m venv .venv
```

Activate it with `source .venv/bin/activate` on macOS/Linux or `.venv\Scripts\activate.bat` in Windows Command Prompt. On Windows, `py` can be used to create the environment. The following commands prepare two visits and start a separate review.

```sh
python -m pip install -r requirements.txt
python app.py prepare examples/synthetic.jsonl demo-review
python app.py review demo-review demo-reviewed.jsonl
```

Read each candidate on your private terminal. Type `APPROVE` to include it, or press Enter to skip. The two synthetic visits should produce two candidates. Choose fresh output paths on reruns. Each line of the reviewed file contains one conversation.

```json
{"conversations":[{"role":"user","content":"Write an example clinical note in discharge-summary style."},{"role":"assistant","content":"...reviewed note..."}]}
```

This is a text-only note-generation task with a fixed instruction. For Unsloth, load the JSONL with the JSON dataset loader and use the `conversations` column with your chosen MedGemma tokenizer/chat template. The file contains ordinary role/content messages without pre-rendered control tokens. A grounded clinical summarization experiment needs paired clinical inputs and verified target summaries. Model training, model weights and patient splits are outside this program.

### Resolve ambiguous values in a private terminal

```sh
python app.py prepare examples/synthetic-pharma.jsonl demo-resolved --resolve
```

With `--resolve`, Wardnote shows nearby source text for each ambiguous occurrence. Type `MASK` or `CLINICAL` to confirm its meaning. An unanswered prompt cancels preparation. The example above may complete without prompts. Without the flag an ambiguous record stops the batch and removes its staging directory. This also applies to PDF blackout. Avoid terminals with logging enabled.

Review requires both the current audit and the matching candidate file. Keep them together in private storage. Use a new local output path on a filesystem supporting hard links, such as NTFS, APFS or ext4. An interrupted review cannot publish an incomplete export. If a candidate is missing, changed or from an old batch, reimport the original records.

### Review research and extraction tasks in a terminal

```sh
python app.py prepare examples/synthetic-pharma.jsonl demo-medication
python app.py review demo-medication research.csv --task pharma
python app.py review demo-medication medication-training.jsonl --task medications
python app.py review demo-medication clinical-training.jsonl --task clinical
```

Answer `y` to keep a suggested passage in the displayed category. Type `APPROVE` for each record to include in this run. Use `research.json` as the target for grouped research JSON. Record numbers in terminal research exports count rows in `candidates.jsonl`, which excludes rejected inputs. Use the browser to add missing quotations. Tag mode minimizes the identifying detail in an extraction dataset. The terminal can also review keyed aliases and shifted dates. If using a site-specific blocklist, supply the same `--blocklist PATH` during preparation and review. The terminal review checks staged text and lacks the original source identifiers available to the browser.

## How records move through the pipeline

```mermaid
flowchart LR
  I[Local text, CSV, JSONL, PDF or image] --> T[Extract text or run Tesseract]
  F[Regional HIMS export or authorized FHIR R4 read] --> T
  T --> S[Identifier rules, site blocklist and optional Presidio]
  S --> R[Tags or keyed aliases and shifted dates]
  R --> V0[Resolve ambiguous values and rescan]
  V0 --> Q[Length and OCR checks]
  Q --> C[Candidate text and JSONL]
  S --> A[Masked audit report]
  C --> H[Local reviewer]
  H --> E[Approved conversations JSONL]
  H --> V[Review exact quotations by task]
  V --> G[Research CSV or JSON]
  V --> X[Extraction training JSONL]
  S --> P[Optional plain-text PDF blackout]
```

| Input | Contract |
| --- | --- |
| UTF-8 TXT | One patient's note per file. Supported labels include `Name:`, `Patient name:` and `UHID:`. |
| UTF-8 CSV or JSONL | One note per row. Required string `text`. Optional strings `patient_id` (local UHID) and `patient_name` provide matching context. Other columns are dropped. Give each JSON field a unique key. Names repeated inside the note still require detection. |
| FHIR R4 JSON | One clinical DocumentReference, textual Observation, DiagnosticReport or single-patient document Bundle. For numeric or coded observations supply a full narrative with units. See the [import guide](regional-hims.md) for supported sections, attachments and limits. |
| UTF-8 HL7 v2 (`.hl7`) | ORU R01 and MDM T02 messages with a single patient and final or corrected text observations. The importer rejects unsupported observations so reviewers can obtain the complete report. |
| PDF | The default extracts its text layer. Image-only pages cause an error. Mixed image/text pages may yield incomplete clinical text. The optional blackout mode has stricter input requirements below. |
| PNG or JPEG | Local Tesseract OCR, one image per note. Install Tesseract and its language packs separately. Check `tesseract --list-langs`. Use e.g. `--ocr-language eng+hin` if both packs are installed. |

The terminal accepts one file or a flat folder of supported files. In the browser, select one or more individual files. A directory is processed in sorted order. Multi-page patient PDFs count as one note. DICOM, arbitrary FHIR collections, Excel workbooks and pixel-data release require separate pipelines. For scanned PDFs, render pages locally and review the OCR text and reading order. Word length and symbol checks cannot reliably detect poor handwriting, fabricated OCR words, or a switched patient.

## Consistent aliases and dates

Generate a private 32-byte key **once per project** in a protected location outside your checkout. The example uses the parent directory for demonstration. Use a hospital-managed secret location for clinical work.

```sh
python -c "import os,secrets; f=os.fdopen(os.open('../hospital-deid.key',os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600),'wb'); f.write(secrets.token_bytes(32)); f.close()"
python batch_scrub.py examples/synthetic.jsonl demo-aliases --key-file ../hospital-deid.key --surrogates --shift-dates
```

Default tag mode emits values such as `<PERSON>` and `<DATE>`. Surrogate mode seeds a local `Faker("en_IN")` instance using HMAC-SHA256 with the normalized name (lowercase, normalized whitespace). For a recognized patient name with a known UHID, a separate UHID-derived seed keeps aliases stable across spelling changes when each visit supplies its spelling. Other detected names use the name-based seed. Use one hospital namespace per key to prevent cross-hospital UHID collisions. A generated name can coincide with another person's name. Keep real identity keys for patient-level train/validation splitting inside the hospital boundary, before export.

Date shifting uses a separate HMAC input and one nonzero offset within ±365 days per patient. Supported calendar forms include ISO dates, day-first numeric dates and English month names in either order, such as `March 15, 2025` and `15 March 2025`. Normalize ambiguous numeric dates to ISO before import. Unparseable detected dates become tags. The key uses the UHID when available, otherwise a single identified patient name. Missing identity produces date tags. Keep the same key, identity normalization and pinned Faker version across runs. Losing or rotating the key changes pseudonyms. Dates, rare diagnoses, narrative details and longitudinal patterns can still identify a person.

## Local names, wards and languages

For structured hospital records, the scrubber looks for patient name variants, additional identifiers, phone numbers and address fields repeated in the narrative. It also checks individual name components, including some names in continuous text. A standalone component can match a clinical term. Check the masked context in **Audit report** and compare it with **Source text**. Manual corrections and undo preserve the structured matches. [Hospital import details](regional-hims.md)

Use `--blocklist PATH` with a private copy of `custom_hospital_blocklist.txt` stored outside Git. The example file in this repository is tracked. Use one literal per line. Include village and ward names, transliterations and local scripts. Built-in rules cover common Aadhaar, ABHA, PAN, phone, postal PIN, contact-handle, labelled UHID and date patterns. The core detector also handles supplied patient names, labelled name fields and some English honorifics. **Unlabelled people and places can survive.**

For English narrative notes, add the optional local Presidio/spaCy recognizer. Install the model before disconnecting.

```sh
python -m pip install ".[ner,test]"
python -m spacy download en_core_web_sm
python app.py prepare examples/synthetic.jsonl demo-ner --spacy-model en_core_web_sm
```

The shared detector recognizes additional form labels, including Hindi `मरीज का नाम`, Marathi `रुग्णाचे नाव` and `पत्ता`, Tamil `நோயாளியின் பெயர்` and `முகவரி`, labelled relatives, and UHID/MRN number fields. Relative names get their own name-based surrogate when aliases are enabled. Validate actual ward forms and narrative spellings with local reviewers.

Use one labelled field per line wherever possible. Wardnote checks for values below a label, including after blank OCR lines. It recognizes common adjacent fields such as Aadhaar, ABHA, NHS number and CPF. If the importer reports an unclear column, separate the fields in a private local copy and import again. Split conflicting chart numbers into separate patient records. Visit and lab IDs are masked separately from the longitudinal patient key.

Check that medication names and doses survived masking. Labels such as **Drug name**, **Generic name** and **Test name** describe clinical fields. When the same number identifies a patient and appears as a dose, confirm only the clinical occurrence. A decision on a status word such as “stable” applies only to that word. The detector can match common composed and decomposed accent encodings of known names. Check spelling variants, transliterations and OCR errors manually.

The runtime loads the installed spaCy package or a local model directory. A missing model fails the batch. Presidio uses the blocklist through a custom PatternRecognizer. The same literals apply in the lightweight mode. OCR language support and clinical entity detection are separate capabilities. English NER performance cannot be assumed for Hindi, Marathi, Tamil, other Indian languages or code-switched notes.

## Permanent PDF blackout

```sh
python app.py prepare discharge.pdf pdf-review --redact-pdf --spacy-model en_core_web_sm
```

This mode accepts plain digital text pages. It refuses pages with images, vector graphics, links, forms or annotations. For detected spans, PyMuPDF maps character bounds, supplements them with `search_for`, then calls `add_redact_annot` and `apply_redactions`. It renders the resulting pages into a fresh raster-only PDF. Source metadata, attachments, prior revisions and selectable source text are excluded. Blackouts always cover detected values, even when the companion text uses aliases. Verify every output visually against its source, including repeated headers and page boundaries. A missed identifier can remain **visible in the pixels**. Approving a JSONL row reviews only its text.

## Audit and dataset review

Preparation creates a new private staging directory. Review writes a separate file to the path you choose.

| File | Use |
| --- | --- |
| `deid_audit_report.json` | Counts of resolved replacement spans, including zero counts for six principal categories. A low-confidence entry contains the 1-based source row, entity, score and masked surrounding words. Scores from 0.40 through 0.65 are included. Each verified candidate has a source row, decision codes, permitted character ranges and a content fingerprint. This detects accidental edits. Protect both files against modification. Fixed clinical cue words remain visible, and other context tokens collapse to ellipses. Counts measure detections. Estimating recall requires labelled reference data. |
| `review-NNNNNN.txt` | Scrubbed candidate indexed by source row. In PDF blackout mode there is also a matching PDF. |
| `candidates.jsonl` | Private staging data in conversational format. Review reads this file. Corrections can be made by fixing the inputs or blocklist and rerunning into a new directory. |
| Your review output | Only records or evidence you explicitly approve for the selected task. Original filenames, UHIDs and audit metadata are excluded from the export schema. |

The filter checks both source and cleaned text after trimming. It skips fewer than 50 characters or more than 30% garbage symbols. Exactly 50 characters and exactly 30% pass. Unicode letters, digits and combining marks are supported. The audit records skip counts. Outputs and keys belong in an encrypted private directory with OS-level access controls, outside synced folders and version control.

## Before research or training on hospital records

1. Establish the hospital's authority for the specific research, training or sharing purpose, ethics review or waiver where applicable, permitted recipients and retention period. Record the decision for the dataset version. [Indian legal and ethics notes](india-governance.md)
2. Run the example on your actual laptop after installing dependencies and turning Wi-Fi off. Include your model and OCR language packs. Confirm a missing dependency fails locally.
3. Have bilingual clinical reviewers annotate a held-out sample across wards, templates and scripts. Measure missed identifiers per entity class and how often a complete note leaks any identifier. Inspect false redactions of clinical terms. Set release thresholds with the hospital. The synthetic tests exercise the software. Measure clinical sensitivity separately on a representative sample.
4. Review remaining quasi-identifiers, rare/unique stories, exact ages, unusual procedures and location combinations. Group splits by patient before export. Evaluate memorization and extraction risk before releasing trained weights.

## Run the tests

For full coverage, install Tesseract with the English language pack and verify that `tesseract --list-langs` includes `eng`. Run the following commands in the project's virtual environment.

```sh
python -m pip install ".[test,ner]" playwright
python -m playwright install chromium
python -m pip check
python check_offline.py
python check_forms.py
python -m pytest -q -ra
```

Check the summary for skipped tests. Linux runners may also need system libraries for Chromium. The [GitHub Actions workflow](../.github/workflows/tests.yml) shows the Ubuntu setup.

HIMS tests exercise the read path against a synthetic R4 server, mapped CSV, document Bundles and regional labels. GitHub Actions runs synthetic tests on Python 3.10 and 3.12. The optional browser tests exercise the hospital import dialog and check that a manual correction revokes approval and reaches both the downloaded training example and the AI preview. The OCR test uses a synthetic scan and a local Tesseract installation with English data. The optional NER test builds a small local fixture model. A synthetic PDF test checks the rendered blackout, retained clinical pixels, output text extraction, attachments and metadata. PyMuPDF is offered under AGPL/commercial terms. Evaluate dependency licensing for your deployment. [PyMuPDF licensing](https://pymupdf.readthedocs.io/en/latest/about.html#license-and-copyright)
