# Contributing to Wardnote

Wardnote is a local clinical-document review tool. Contributions must preserve the review gates, keep source identifiers private, and use invented data for every example and test.

## Before you start

- Read the [developer setup and architecture](README.md#develop-wardnote).
- Review the [privacy and storage safeguards](docs/user-guide.md#before-using-real-data).
- Never commit patient records, hospital screenshots, private blocklists, credentials, downloaded exports or provider transcripts.
- Treat synthetic fixtures as public data, even if they resemble real clinical records.

## Set up the project

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install ".[test,ner]" playwright
python -m playwright install chromium
python check_offline.py
python app.py ui --hospital-mode
```

The browser server binds to `127.0.0.1`. Start in hospital mode for development so external AI and built-in copying remain disabled.

## Project map

- `app.py` and `batch_scrub.py` provide CLI entry points.
- `src/ui.py` implements the local HTTP server and browser API.
- `src/web/` contains the browser interface and bundled assets.
- `src/scrubber.py` detects identifiers and applies masking.
- `src/final_review.py` applies reviewer edits and enforces comparison gates.
- `src/evidence.py` and `src/export_medgemma.py` create research and training outputs.
- `src/hims.py`, `src/fhir_client.py` and `src/hl7.py` handle hospital imports.
- `tests/` contains pytest coverage; `check_offline.py` and `check_forms.py` cover offline and synthetic-template checks.

## Make a change

1. Create a focused branch and keep changes small.
2. Add or update synthetic fixtures before changing detector expectations.
3. Preserve the rule that a record remains unreviewed until the current version is compared and approved.
4. Update directly related documentation, including the README, user guide or release notes.
5. Run the smallest relevant test first, then the complete local suite.

Useful targeted checks:

```sh
python -m pytest -q -ra tests/test_ui.py
python -m pytest -q -ra tests/test_scrubber.py
python -m pytest -q -ra tests/test_final_review.py
python -m pytest -q -ra tests/test_hims.py
python -m pytest -q -ra tests/test_ocr_scans.py
python check_forms.py --site-cases examples/synthetic-site.jsonl
```

## Full validation

Install Tesseract with `eng`, `hin` and `mar`, then run:

```sh
python -m pip check
python check_offline.py
python check_forms.py
python check_forms.py --site-cases examples/synthetic-site.jsonl
python check_forms.py --site-cases examples/synthetic-hospital.jsonl
python check_forms.py --site-cases examples/synthetic-languages.jsonl
python -m pytest -q -ra
```

The GitHub Actions workflow in `.github/workflows/tests.yml` is the reference environment.

## Pull request checklist

- [ ] The change uses invented or synthetic data only.
- [ ] Privacy, approval and export behavior remain intact.
- [ ] Automated tests cover the changed behavior.
- [ ] Documentation and CLI help reflect the change.
- [ ] The full validation suite passes, or skipped checks are reported.
- [ ] Downloads, temporary files and browser state are not committed.
