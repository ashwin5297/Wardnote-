# Wardnote user guide

[Quick start](../README.md#quick-start) · [Browser review](#open-the-wardnote-review-interface) · [Terminal review](#try-it-with-the-synthetic-visits) · [File formats](#how-records-move-through-the-pipeline) · [Audit reports](#audit-and-dataset-review)

Run the commands in this guide from the project root, the folder containing `app.py`. Use Python 3.10 or newer. The examples assume an active virtual environment. If you followed the [quick start](../README.md#quick-start) without activating one, replace `python` with `.venv/bin/python` on macOS or Linux, or `.\.venv\Scripts\python.exe` on Windows.

**Clinical workflows is a fictional demo only.** [Try the v0.12.1 worklist](clinical-workflows.md) to check identity, verify result status and review corrections. Closing, clearing or reloading the tab discards assignments and acknowledgments. Keep authoritative records and handovers in the hospital system.

**Upgrading from 0.10.1 or earlier** — Prepare a new folder from the originals and review each record again. Wardnote rejects staged batches from 0.10.1 and earlier. Treat all earlier PDFs as unreviewed, including when someone approved the corresponding text. [Upgrade and cleanup guidance](release-0.10.2.md)

## Open the Wardnote review interface

Install the dependencies, check the local workflow and start the server.

```sh
python -m pip install -r requirements.txt
python check_offline.py
python app.py ui
```

Run `python check_offline.py` from the extracted folder after installation. It uses built-in synthetic text and a temporary PDF. It checks clinical decisions, local preview, research and training outputs, PDF blackout and outbound Python socket attempts. The check needs no login, API key, browser or patient records. It exits with an error if a check fails. A successful run does not verify the browser, live hospital systems, optional OCR, local NER or other applications on your laptop.

For a broader local test, run `python check_forms.py`. It checks 960 synthetic form layouts for exposed names and IDs, missing medication details and lost denials in the cleaned text and unreviewed staging record. It runs without an AI account or hospital connection.

Open **http://127.0.0.1:8765** in your browser. To choose a different local port, use `python app.py ui --port 8766`. The server binds to this laptop's loopback interface. All interface assets, including fonts, are bundled.

![Wardnote reviewing a synthetic discharge summary](wardnote-review.png)

- Select one of the three synthetic examples, choose **Import documents**, or paste a note. The first successful import replaces the examples. Each CSV/JSONL row is a separate reviewable record.
- Switch between **Proposed text** and **Source text** to inspect the extracted narrative and highlighted spans. Choose **Fields** to see a table of detected entity types and source values. Both source views display original identifiers. **Audit report** lists masked low-confidence findings for the session.
- Records start **Unreviewed** even if the detector finds nothing. Choose the authorized task, then **Compare & approve**. Read the entire private source and proposed output. Check unlabelled names, ages, jobs, locations and rare combinations in every language. Check units, doses and denials. With OCR, compare against the original document too.
- Use **Redact text** for anything missed. Select a phrase in **Source text**, or type it in the dialog. Inspect all matches, then choose **Apply to record**. Applying or undoing a mask clears all approvals and selected evidence and reruns checks.
- Complete the [four checks for identifying details](#review-combinations-of-details). Confirm that you are authorized for the selected task, confirm the comparison and choose **Approve record** only when satisfied. For extraction, also review and approve the evidence. Where available, Copy and export require the same task approval. Research Copy includes only the approved research row. These are reviewer attestations. The hospital must control access to the laptop and verify reviewer identity, authorization and training.
- Clear the session to discard the active review and close the server with Ctrl+C. [Protect copies outside the tab](#protect-local-copies).

The interface uses tag redaction. You can launch it with `--spacy-model en_core_web_sm`, `--blocklist PATH`, or `--ocr-language eng+hin` after installing the corresponding local models or language packs. Images require Tesseract. Use the batch command for keyed aliases, shifted dates and PDF blackout. Browser import accepts up to 12 MiB per file, 250 records and one million extracted text characters per file.

## Resolve a blocked record

A chart number can also appear as a dose or lab value. The review desk marks an unresolved record **Blocked** and disables the built-in copy, approval, AI and export actions for that record. Other eligible records remain available.

1. Open **Resolve findings** in a private setting. The highlighted text and nearby words come from the original record.
2. Choose **Mask as private** or, where available, **Keep as a clinical value** for each highlighted occurrence. When uncertain, leave it blocked and obtain a clinical review.
3. Choose **Apply decisions**, compare the result with the source, then approve separately for the intended purpose. Changing a decision clears all approvals. Adding or undoing a manual mask also resets prior decisions.
4. If the second scan still sees a possible identifier, use **Redact text** or reimport with an updated site blocklist. Only ambiguous values offer a clinical exception. The exception applies to the exact reviewed text. Changing a passage selection or destination invalidates the sharing preview.

The local interface necessarily displays source identifiers during review. Keep it away from screen sharing and unapproved browser extensions. Wardnote cannot control operating system screenshots, browser selection or external clipboard tools.

### Check split identifiers and adjacent doses

A chart number can be split by spaces or copied with a nonbreaking hyphen. For example, check that `UHID: DEMO–8829` loses both the prefix and the digits. A matching number in another part of the record can be a clinical fact. If a number next to an ID or phone number could be a dose or interval, compare it with the source, including its unit. Decide on each occurrence separately. Leave the note blocked if the number is unclear. For OCR, check the original image too.

### Review age and occupation

Try the invented note below with **Import documents → Paste text**.

```text
A 94-year-old woman is the only lighthouse keeper in her village.
Continue metformin 500 mg daily. No adverse reactions were reported.
```

Wardnote masks the age and occupation in the proposed text. Open **Resolve findings**. Choosing **Mask as private** for `94` leaves the occupation unresolved. Mask the occupation separately. Confirm that the job title has gone and the dose and denial remain. Then compare both texts for the selected task.

An **Occupation** finding requires masking. When a phrase near an age could also be clinical, **Potentially identifying description** permits an exception for just that occurrence. Only keep confirmed clinical text. If the rules would erase an essential clinical fact, leave the note out and obtain a local review.

The rules cover selected occupation labels, including `Occupation`, `Profession`, `Job title`, `पेशा` and `व्यवसाय`, and English cues such as “works as” and “retired”. They can miss local idioms, unusual phrasing, OCR errors or an indirect description of someone's work. Review employers, locations, family ties and rare histories separately. Add local terms to a private blocklist and [test your own invented cases](#test-local-templates).

## Choose a language

[Open an illustrated guide in your language](../README.md#illustrated-guides). Each guide uses a fictional record from the regression tests.

Use **Final review language** on the review desk. It changes the decisions for ambiguous values, the four risk prompts, the choice of broader phrases, match feedback, approval statements and hospital safety confirmations. Other controls, errors, extraction categories and training prompts are primarily in English. The app does not send text out for translation. Previously applied changes keep their original wording when you switch languages. Choose a replacement that fits the note, or mask the detail. Arabic and Urdu prompts use right-to-left text. Install appropriate system fonts if characters appear as empty squares.

The list follows the [2026 Ethnologue figures for total first- and second-language speakers](https://en.wikipedia.org/wiki/List_of_languages_by_total_number_of_speakers#Ethnologue_(2026)). Rankings differ by year and how languages are grouped. These are ten review options, not a limit on the scripts you can import.

| Review language | Terminal code | Tesseract pack | Example chart label |
| --- | --- | --- | --- |
| English | `en` | `eng` | MRN |
| Mandarin Chinese, Simplified | `zh` | `chi_sim` | 病历号 |
| Hindi | `hi` | `hin` | रोगी आईडी |
| Spanish | `es` | `spa` | Número de historia clínica |
| Modern Standard Arabic | `ar` | `ara` | رقم الملف الطبي |
| French | `fr` | `fra` | Numéro de dossier |
| Bengali | `bn` | `ben` | রোগীর নম্বর |
| Portuguese | `pt` | `por` | Número do prontuário |
| Indonesian | `id` | `ind` | Nomor rekam medis |
| Urdu | `ur` | `urd` | مریض نمبر |

Label rules run together on every note so mixed-language records can be checked. The [ten synthetic forms](../examples/synthetic-languages.jsonl) cover selected patient names, chart identifiers, addresses, phones, dates of birth, ages and jobs alongside dose, negation and follow-up text. Each case includes a location description for a human to edit. Free narrative, dialects, transliteration, unlabelled names and local identifiers need separate validation. Optional spaCy detection and automatic evidence suggestions target English.

**For images**, choose **Import documents → Upload files → Image OCR**. Install [Tesseract language data](https://tesseract-ocr.github.io/tessdoc/Data-Files.html) locally before disconnecting. Check `tesseract --list-langs`. For a mixed-language scan, start the server with a combination such as `python app.py ui --hospital-mode --ocr-language hin+eng` and choose **Server default**. A menu choice overrides this setting for images. For terminal review, use for example `python app.py review-direct note.txt approved.jsonl --review-language hi --ocr-language hin+eng`, replacing `note.txt` with an image when needed. Use the same OCR settings for staging and review.

**Check the original image.** OCR may detach a field from its label, reverse characters, corrupt a chart number or change a unit. Wardnote stops some damaged ID fields. It cannot establish that a plausible number or a translated phrase is correct. Compare every digit, unit, denial and interval with the original scan. Correct the text locally and reimport, or skip the record. Have a fluent reviewer validate prompts and synthetic versions of the actual hospital forms before use.

### Try the OCR examples

These invented forms exercise local Tesseract on printed text. They contain a fictional name, a dose, a statement that the patient did not vomit and a follow-up interval. Install the listed language packs and run `python app.py ui --hospital-mode --ocr-language hin+mar+eng`. In **Import documents**, keep **Image OCR → Server default** for the mixed scan. For Marathi alone, start with `--ocr-language mar` and keep **Server default**.

| Scan | Tesseract setting | Remove | Preserve after review |
| --- | --- | --- | --- |
| [Hindi](../examples/synthetic-ocr-hi.png) | `hin` | Name after `नाम` | `500 मिलीग्राम`, `उल्टी नहीं हुई`, `48 घंटे` |
| [Marathi](../examples/synthetic-ocr-mr.png) | `mar` | Name after `नाव` | `500 मिलिग्रॅम`, `उलटी नाही`, `48 तासांनी` |
| [Mixed Hindi, Marathi and English](../examples/synthetic-ocr-mixed.png) | `hin+mar+eng` | Name and `SYN-8829` | `metformin 500 mg`, `उलटी नाही`, `48 hours` |

Wardnote can flag the negation as a possible name. Compare the exact phrase to the scan before choosing **Keep as a clinical value**. Leave uncertain cases blocked. Run `python -m pytest -q -ra tests/test_ocr_scans.py` to see which real OCR tests ran or were skipped. These examples do not measure performance on handwriting, poor scans or your hospital’s forms.

## Review combinations of details

Under **Compare & approve → Could this still identify someone?**, consider what a neighbour, coworker or relative could recognize across the entire record. Check each group even if Wardnote displays no hints.

| Check | What to look for |
| --- | --- |
| Age and dates | Exact age, birth date, anniversary or an identifiable sequence of calendar dates. Preserve clinically necessary intervals. |
| Small places | A hamlet, landmark, ward, route or description of a single house. Click a suggested word to locate it, then select the complete identifying phrase. |
| Rare jobs or diagnoses | An unusual role, procedure or combination of diagnoses that narrows the group. |
| Distinctive events | A rescue, public accident, award or unusual journey. Link clues across sentences and check related visits separately. |

Try the first [invented discharge summary](../examples/synthetic-hospital.jsonl). After masking age and occupation, select **the hamlet beyond the northern ferry stop** in **Proposed output**, or type the exact phrase. Choose **Generalize · a local area** and **Apply change**. The proposed sentence becomes “She lives in a local area.” Check that metformin 500 mg twice daily, “No hypoglycaemia” and the 48-hour follow-up survive.

![Synthetic comparison showing a selected location description and a broader replacement](wardnote-comparison.png)

Use **Next match** for repeated phrases. Each change applies to one occurrence. **Redact** replaces it with `<PRIVATE>`. Generalizations come from a fixed list. Choose one only if it remains true. Skip records where removing a clue would change essential clinical meaning.

Editing or undoing reruns the checks, resets the comparison and clears **all** task approvals and selected evidence for the record. Read the new text alongside the unchanged source. Confirm all four groups and the comparison again. For an already approved task, use **Undo approval** to reopen comparison. If changing earlier masks would invalidate final edits, undo the final edits first. Changes do not rewrite originals, staged candidates, PDFs, earlier exports or messages.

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
2. Choose **Compare & approve**, check both texts, confirm and select **Approve record → Review evidence**. Check each suggested quotation against the note. Select only the passages needed for the authorized purpose. To supply a missing passage, choose its category and paste an exact, complete sentence or field under **Add a quotation**.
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

**Start locally.** Choose an extraction task, compare and approve the record, then choose **Review evidence**. This uses local rules. The default launch hides **Share excerpts** and disables external destinations even when API credentials are present.

**Enable only destinations authorized by the institution.** The startup option controls which destinations Wardnote offers. Wardnote cannot verify a hospital agreement, the logged-in account, provider retention or whether a particular use is permitted. An individual subscription alone provides no such authorization.

| Example startup command | Enables |
| --- | --- |
| `python app.py ui --allow-ai ChatGPT` | Manual copy into an authorized ChatGPT chat |
| `python app.py ui --allow-ai Claude` | Manual copy into an authorized Claude chat |
| `python app.py ui --enable-ai-api --allow-ai OpenAI` | Configured OpenAI API |
| `python app.py ui --enable-ai-api --allow-ai Anthropic` | Configured Anthropic API |

Repeat `--allow-ai` for each authorized destination. For API use, configure `OPENAI_API_KEY` and `WARDNOTE_OPENAI_MODEL` or `ANTHROPIC_API_KEY` and `WARDNOTE_ANTHROPIC_MODEL` in the local process environment. Keep secrets out of commands, files in Git and browser forms. Provider API billing is separate from a chat subscription. [OpenAI billing](https://help.openai.com/en/articles/9039756-billing-settings-in-chatgpt-vs-platform) · [Anthropic billing](https://support.claude.com/en/articles/9876003)

1. Try a synthetic note. Choose the task, compare the source and proposed output, then approve the record. Open **Share excerpts** and choose the authorized destination.
2. Select only necessary complete passages. None are selected initially. Include qualifications and denials needed to interpret each statement. The app rejects selecting all passages. For a single-passage note or a task needing the whole record, use local review.
3. Choose **Check selected passages**. The local service rescans your selection using source identifiers, configured rules and any exact clinical exceptions. If blocked, correct the record on the review desk and repeat the comparison. If the preview appears, read every word for missed identifiers and rare combinations. Changing the destination or passages clears the preview.
4. Check the intended account and confirm permission for this exact message. For chat, use **Copy reviewed prompt**, open a new authorized chat and paste only that message. Paste its JSON reply back into Wardnote and choose **Check response**. This route works without an API key. For the API, choose **Send preview**. Only the instructions and selected text are used as the clinical prompt. The request also includes credentials and model parameters. OpenAI requests set `store: false`. Provider policies still apply.
5. Check every quotation and its context locally. The validator checks the format and verbatim passages. It cannot establish clinical meaning. For research and extraction training, use **Review evidence** to approve quotations. The training input still includes the full approved note locally. In note-generation mode the clinical extraction JSON is a separate download.

The session audit records successful prompt copies or API attempts with the destination, time and preview fingerprint. Wardnote cannot observe what you paste into a chat. Each optional skill archive (`wardnote-pharma.zip` or `wardnote-extract.zip`) contains just an instruction file. The ordinary prompt also works without installing a skill. [Claude skill installation](https://support.claude.com/en/articles/12512180-using-skills-in-claude) · [ChatGPT skill availability](https://help.openai.com/en/articles/20001066-skills-in-chatgpt)

## Try it with the synthetic visits

If you followed the quick start, reuse the same environment. Otherwise, open a terminal in the project root and create a virtual environment.

```sh
python -m venv .venv
```

Activate it with `source .venv/bin/activate` on macOS/Linux or `.venv\Scripts\activate.bat` in Windows Command Prompt. On Windows, `py` can be used to create the environment. The following commands prepare two visits and start a separate review.

```sh
python -m pip install -r requirements.txt
python app.py prepare examples/synthetic.jsonl demo-review
python app.py review demo-review demo-reviewed.jsonl --source examples/synthetic.jsonl
```

Use a private terminal with logging off. Review displays the original extracted text alongside the proposed version. In either terminal workflow, type `EDIT` to select an exact phrase on one line. Choose the occurrence if prompted, then enter `redact` or one of the displayed generalization keys. Use `UNDO` to reverse the last change. For multi-line phrases, use the browser. After every change, compare both texts again. Type `COMPARED` to confirm authorization, all four checks and the comparison of this version, then `APPROVE` to include the record. Press Enter at either step to skip it. The two synthetic visits should produce two candidates. Choose fresh output paths on reruns. Each line of the reviewed file contains one conversation.

```json
{"conversations":[{"role":"user","content":"Write an example clinical note in discharge-summary style."},{"role":"assistant","content":"...reviewed note..."}]}
```

This is a text-only note-generation task with a fixed instruction. For Unsloth, load the JSONL with the JSON dataset loader and use the `conversations` column with your chosen MedGemma tokenizer/chat template. The file contains ordinary role/content messages without pre-rendered control tokens. A grounded clinical summarization experiment needs paired clinical inputs and verified target summaries. Model training, model weights and patient splits are outside this program.

### Review without a staging batch

```sh
python app.py review-direct examples/synthetic.jsonl demo-direct.jsonl
python app.py review-direct examples/synthetic-pharma.jsonl demo-direct.csv --task pharma
```

This mode reads one original at a time, applies tag masking and prompts for local decisions. Use `MASK` for an occupation. For a possible clinical collision, choose `MASK` or `CLINICAL`. Review the private source and proposed text. Type `COMPARED` only if you are authorized and have completed the comparison. For evidence tasks, choose quotations and check the selection. Type `APPROVE` to include the record, or press Enter at the comparison or approval prompt to skip it.

This command creates no candidate JSONL, text copies, review PDFs or batch audit. Only approved records enter a private temporary output in the destination directory. The complete file is published at the end. Check for leftovers after crashes. Original files, terminal scrollback and the final export remain sensitive. Use the staged workflow for aliases, date shifting, PDF blackout or a batch audit. Use a new destination on a filesystem supporting hard links.

### Resolve ambiguous values in a private terminal

```sh
python app.py prepare examples/synthetic-pharma.jsonl demo-resolved --resolve
```

With `--resolve`, Wardnote shows nearby source text for each ambiguous occurrence. Use `MASK` for an occupation. For other ambiguous findings, type `MASK` or `CLINICAL` to confirm the meaning. An unanswered prompt cancels preparation. The example above may complete without prompts. Without the flag an ambiguous record stops the batch and removes its staging directory. This also applies to PDF blackout. Avoid terminals with logging enabled.

Review requires the current audit, matching candidates and `--source` pointing to the original file or flat input folder in the same order. Use the same `--ocr-language` when applicable. The app checks the extracted text against the stored fingerprint before presenting each candidate. A mismatch stops the export. Keep them together in private storage. Use a new local output path on a filesystem supporting hard links, such as NTFS, APFS or ext4. An interrupted review cannot publish an incomplete export. If a candidate is missing, changed or from an old batch, reimport the original records.

### Review research and extraction tasks in a terminal

```sh
python app.py prepare examples/synthetic-pharma.jsonl demo-medication
python app.py review demo-medication research.csv --source examples/synthetic-pharma.jsonl --task pharma
python app.py review demo-medication medication-training.jsonl --source examples/synthetic-pharma.jsonl --task medications
python app.py review demo-medication clinical-training.jsonl --source examples/synthetic-pharma.jsonl --task clinical
```

After confirming the comparison with `COMPARED`, answer `y` to keep a suggested passage in the displayed category. Type `APPROVE` for each record to include in this run. Use `research.json` as the target for grouped research JSON. Record numbers in terminal research exports count rows in `candidates.jsonl`, which excludes rejected inputs. Use the browser to add missing quotations. Tag mode minimizes the identifying detail in an extraction dataset. The terminal can also review keyed aliases and shifted dates. If using a site-specific blocklist, supply the same `--blocklist PATH` during preparation and review. The terminal comparison shows the extracted narrative. Check separate identity columns and the original document as needed.

## How records move through the pipeline

```mermaid
flowchart LR
  I[Local text, CSV, JSONL, PDF or image] --> T[Extract text or run Tesseract]
  F[Regional HIMS export or authorized FHIR R4 read] --> T
  T --> S[Identifier rules, site blocklist and optional Presidio]
  S --> R[Tags or keyed aliases and shifted dates]
  R --> V0[Resolve ambiguous values and rescan]
  V0 --> Q[Length and OCR checks]
  Q --> C[Unreviewed local text]
  S --> A[Masked audit report]
  C --> H[Compare with source and approve for task]
  H --> E[Approved conversations JSONL]
  H --> V[Review exact quotations by task]
  V --> G[Research CSV or JSON]
  V --> X[Extraction training JSONL]
  Q --> P[Optional private PDF preview. Always unreviewed. Never export.]
```

| Input | Contract |
| --- | --- |
| UTF-8 TXT | One patient's note per file. Supported labels include `Name:`, `Patient name:` and `UHID:`. |
| UTF-8 CSV or JSONL | One note per row. Required string `text`. Optional strings `patient_id` (local UHID) and `patient_name` provide matching context. For standard file imports, text values in `occupation`, `profession`, `job_title` or `job title` can flag a matching phrase in the note. Only matching text is forwarded into the review. Other columns are dropped. Give each JSON field a unique key. Names repeated inside the note still require detection. |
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

## Test local templates

Recreate your hospital's templates **with invented data only**. Start with [eleven synthetic examples](../examples/synthetic-site.jsonl). Include each language and script, case variations, unlabelled and wrapped names, identifiers that resemble doses, unusual age and job combinations, and negative clinical findings. The detector flags some capitalized, lowercase and Devanagari names and some ages for review. These rules can miss other names and flag ordinary language.

```sh
python check_forms.py --site-cases examples/synthetic-site.jsonl
python check_forms.py --site-cases examples/synthetic-hospital.jsonl
python check_forms.py --site-cases examples/synthetic-languages.jsonl
```

For your own local JSONL, replace the path, optionally adding `--blocklist PATH` and `--spacy-model MODEL` to match your launch settings. Each line needs `text`, a nonempty `must_mask` list of private strings, a nonempty `must_keep` list of clinical strings and `expected` set to `blocked` for unresolved findings or `unreviewed` for a record awaiting comparison. All test strings must appear in the original text. The command checks the proposed text again after masking age alone when other questions remain and after masking all flagged occurrences. It reports failing line numbers without printing notes. A passing example covers only that template and those values. Keep site fixtures private.

The [15 hospital-style examples](../examples/synthetic-hospital.jsonl) add OCR substitutions, Hindi, Marathi, Tamil and English text, repeated values, rare histories and clues across sentences. Build cases from each local template with fictional values and have fluent clinicians verify the expectations.

Two optional fields simulate reviewer actions in the test runner only. `confirm_clinical` lists exact, uniquely flagged clinical values, such as a dose that matches a chart number. Other flagged values are masked. `review_edits` lists exact, unique phrases and replacement keys, such as `{"text":"the hamlet beyond the northern ferry stop","action":"area"}`. Include each phrase in `must_mask`. The runner checks all other required removals before these edits, checks the clinical text after decisions and each edit, and verifies every removal in the final candidate. An example that needs a simulated edit demonstrates a limitation of automatic detection.

## Permanent PDF blackout

**Private previews only. Do not release a PDF.** The browser reviews extracted text. The optional terminal command below creates a separate visual preview during preparation. It can still contain a landmark, name or clinical detail that you later remove from the text. Final comparison, edits and approval apply only to the text export. Wardnote has no PDF approval or release operation.

```sh
python app.py prepare discharge.pdf pdf-review --redact-pdf
```

The preview goes in `pdf-review/unreviewed-pdfs/UNREVIEWED-000001.pdf`. Every page has a red warning below the original image. Keep the whole staging directory private. Choose a destination outside it for approved JSONL, JSON or CSV. Omit `--redact-pdf` to avoid making a preview.

In this fictional example the preview still shows the ferry stop. A reviewer can remove that landmark from the approved text. The PDF stays private and unchanged.

![Blackout preview of a fictional note. The name and MRN are covered but a location remains visible above the red UNREVIEWED warning.](images/unreviewed-pdf.png)

This mode accepts plain digital text pages. It refuses pages with images, vector graphics, links, forms or annotations. For detected spans, PyMuPDF maps character bounds, supplements them with `search_for`, then calls `add_redact_annot` and `apply_redactions`. It renders the resulting pages into a fresh raster-only PDF. Source metadata, attachments, prior revisions and selectable source text are excluded. A missed identifier can remain **visible in the pixels**.

## Audit and dataset review

Preparation creates a new private staging directory. Review writes a separate file to the path you choose.

| File | Use |
| --- | --- |
| `deid_audit_report.json` | Counts of resolved replacement spans, including zero counts for six principal categories. A low-confidence entry contains the 1-based source row, entity, score and masked surrounding words. Scores from 0.40 through 0.65 are included. Each staged record has a source row, decision codes, permitted character ranges, a salted fingerprint of the extracted source and a fingerprint of the proposed text and ranges. This detects accidental edits. Protect both files against modification. Fixed clinical cue words remain visible, and other context tokens collapse to ellipses. Counts measure detections. Estimating recall requires labelled reference data. |
| `review-NNNNNN.txt` | Scrubbed text candidate indexed by source row. |
| `unreviewed-pdfs/UNREVIEWED-NNNNNN.pdf` | Optional private preview. Its audit status stays `unreviewed`, even after text approval. |
| `candidates.jsonl` | Private staging rows with `status` set to `unreviewed` and a `text` field. Only review creates training conversations. Corrections can be made by fixing the inputs or blocklist and rerunning into a new directory. |
| Your review output | Only records or evidence you explicitly approve for the selected task. Original filenames, UHIDs and audit metadata are excluded from the export schema. |

The filter checks both source and cleaned text after trimming. It skips fewer than 50 characters or more than 30% garbage symbols. Exactly 50 characters and exactly 30% pass. Unicode letters, digits and combining marks are supported. The audit records skip counts. Outputs and keys belong in an encrypted private directory with OS-level access controls, outside synced folders and version control.

## Hospital mode

```sh
python app.py ui --hospital-mode
```

Check the **Hospital mode** banner before opening a record. External AI endpoints, chat transfers, skill downloads and built-in copying are disabled for the session. The server refuses `--allow-ai` and `--enable-ai-api` in this mode. Local evidence review still works. An explicitly configured FHIR connection is separate. Leave `--fhir-base` unset for offline work.

Before any browser export or audit download, check the filename and confirm approved encrypted storage outside cloud sync. The browser chooses its download directory or shows a save prompt. Wardnote cannot see the directory, encrypt the file or verify its destination. Cancel the download if you cannot verify storage.

Clearing removes the active queue, changes, approvals and unsaved audit from this tab. Originals, downloads, saved reports, existing clipboard history, staging files, backups and prior provider copies remain. Hospital mode does not restrict screenshots, other applications or someone who can restart the server. Use hospital-managed access controls.

## Protect local copies

Use an encrypted volume with private permissions and no cloud sync for originals, staging, browser downloads, temporary files, exports and keys. Configure the browser to ask where to save each file. Keep these locations outside Git. On POSIX, Wardnote creates private staging folders and restricts staged files and terminal exports to the owner. Check Windows access controls separately.

- **Clipboard controls** are available with `python app.py ui --no-clipboard`. This disables the Copy button and manual chat options and cancels normal copy and cut events on the page. It leaves authorized file export available. It cannot clear old clipboard entries, stop screenshots, control other apps or restrict a user with access to the machine. Separately enabled provider APIs have their own controls.
- **Browser imports** use memory for TXT, CSV, JSONL, FHIR JSON, HL7 and PDF. PNG and JPEG bytes go through a pipe to local Tesseract. Wardnote does not save the upload to a temporary source file. This applies in both modes and on parsing errors. Protect browser caches, operating system swap, crash dumps and third-party tools separately.
- **OCR storage** can be directed to an existing encrypted, non-syncing directory with `python app.py ui --hospital-mode --private-dir PATH`. Wardnote passes this path to Tesseract as `TMPDIR`, `TEMP` and `TMP`. On POSIX it must be owned by the current user with owner-only access, for example mode `0700`. Check that local tools honor these settings. This option does not set the browser download folder.
- **Clearing a session** discards the active review. Clipboard history, downloads, terminal scrollback, batch files, backups and messages already shared can remain. Disable clipboard sync and history, avoid recording the screen or terminal, and use a managed browser without unapproved extensions or online text services.
- **After review**, account for `candidates.jsonl`, text, any PDF files, the audit and final exports. Apply the hospital's retention and disposal policy to each copy. Wardnote cannot encrypt the disk, verify sync settings, erase backups or retract a prompt.

## Before research or training on hospital records

1. Establish the hospital's authority for the specific research, training or sharing purpose, ethics review or waiver where applicable, permitted recipients and retention period. Record the decision for the dataset version. [Indian legal and ethics notes](india-governance.md)
2. Run the example on your actual laptop after installing dependencies and turning Wi-Fi off. Include your model and OCR language packs. Confirm a missing dependency fails locally.
3. Have bilingual clinical reviewers annotate a held-out sample across wards, templates and scripts. Measure missed identifiers per entity class and how often a complete note leaks any identifier. Inspect false redactions of clinical terms. Set release thresholds with the hospital. The synthetic tests exercise the software. Measure clinical sensitivity separately on a representative sample.
4. Review remaining quasi-identifiers, rare/unique stories, exact ages, unusual procedures and location combinations. Group splits by patient before export. Evaluate memorization and extraction risk before releasing trained weights.

## Run the tests

For full coverage, install Tesseract with English, Hindi and Marathi language packs and verify that `tesseract --list-langs` includes `eng`, `hin` and `mar`. Run the following commands in the project's virtual environment.

```sh
python -m pip install ".[test,ner]" playwright
python -m playwright install chromium
python -m pip check
python check_offline.py
python check_forms.py
python check_forms.py --site-cases examples/synthetic-site.jsonl
python check_forms.py --site-cases examples/synthetic-hospital.jsonl
python check_forms.py --site-cases examples/synthetic-languages.jsonl
python -m pytest -q -ra
```

Check the summary for skipped tests. Linux runners may also need system libraries for Chromium. The [GitHub Actions workflow](../.github/workflows/tests.yml) shows the Ubuntu setup.

HIMS tests exercise the read path against a synthetic R4 server, mapped CSV, document Bundles and regional labels. GitHub Actions runs synthetic tests on Python 3.10 and 3.12. The optional browser tests exercise the hospital import dialog and check that a manual correction revokes approval and reaches both the downloaded training example and the AI preview. The OCR tests use fictional English, Hindi, Marathi and mixed-script scans with local Tesseract language data. The optional NER test builds a small local fixture model. A synthetic PDF test checks the rendered blackout, retained clinical pixels, output text extraction, attachments and metadata. PyMuPDF is offered under AGPL/commercial terms. Evaluate dependency licensing for your deployment. [PyMuPDF licensing](https://pymupdf.readthedocs.io/en/latest/about.html#license-and-copyright)
