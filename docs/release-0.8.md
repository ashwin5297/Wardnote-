# Wardnote 0.8.0 audit and verification

The audit started with commit `3b886f8`. All 116 baseline tests passed. Additional synthetic examples reproduced patient identifiers in an approved note download and a local AI preview. No patient records, live hospital endpoint or live AI provider were used in verification.

**Upgrade action** — Reimport original documents from protected local storage. Review earlier releases for the problems below. Old exports, existing model weights, messages and clipboard history cannot be recalled by this update. Follow the hospital's incident process if an unauthorized disclosure may have occurred.

## Findings and repairs

| Finding | Changed behavior | Regression coverage |
| --- | --- | --- |
| Family-first names, relatives, inline form fields and birth dates reached candidates | Mask the full labelled value, including common international layouts. Preserve recognized adjacent clinical fields. | Synthetic names, Indian scripts, international form labels, numeric and textual dates, date shifts |
| The note-generation path could release details caught by the AI detector | Run a residual check before creating an eligible record. A blocked record cannot use the built-in approval, copy, AI or dataset actions. | Hidden character in an address, labelled people and places, actual browser downloads |
| The same number could identify a patient and describe a dose or a lab result | Ask for an occurrence-specific decision. Apply it locally to the reviewed version. Edits invalidate approvals. | Numeric FHIR subject, platelet count, eponym, repeated dose in PDF and browser, signed browser check |
| A linked FHIR observation with conflicting or missing patient identity could be included | Verify clinical section subjects against document references and scoped identifiers. Reject conflicting or unverified subjects on linked clinical resources. | Matching references, missing subject, different patient, conflicting identifier with a matching reference |
| A selected substring could reverse a denial | Validate against complete passages across local suggestions, manual entry and AI replies. Keep ordinary wraps, heading values and qualifications together. | Denied rash, negative reaction, blank lines, abbreviations, clipped reply |
| Normalization changed scientific notation and clinical units | Use a separate detection copy. Retain the original notation and map suspected spans back to it. | Exponents, micro units, fractions, invisible separators |
| Old or edited staging files could be approved | Require the current review format and matching candidate fingerprints. Publish the terminal result only after the complete review. | Legacy, modified, malformed and incomplete inputs, existing output path |
| A duplicate PDF search could mask a reviewed clinical occurrence | Supplement matched glyphs only with overlapping search results. Require ambiguity resolution before writing. | Raster inspection of both chart number and equal dose, retained text pixels, metadata and attachment removal |

## Local verification results

Three successive full runs each passed **161 tests** with no skips. Each reported one third-party AnyIO warning about a future pytest API change. Clean wheel installation, dependency checks and offline export checks also passed in each round. These are local Linux results. The hosted workflow has yet to run.

## How to verify

For a quick laptop check after installing the core dependencies, run `python check_offline.py` from the checkout. The check uses a temporary directory and synthetic input.

Use an isolated checkout with synthetic fixtures. Install the test and NER extras, Playwright Chromium and the Tesseract English language pack as described in the README. Run `python -m pytest -q -ra`. Check the list of skipped tests. A missing optional dependency reduces coverage.

The local verification configuration used Python 3.12 on Linux with Chromium, Tesseract, a local spaCy fixture and Presidio. The suite exercises simulated hospital and AI responses. The separate installation check builds a wheel, installs it in a new environment using locally cached wheels, checks dependencies, and runs the installed entry points outside the source tree. An offline check disallows outbound connection attempts by the application and external browser requests while exercising synthetic HL7 import, review, research CSV and JSON, conversational training data and the local AI preview. The GitHub workflow is included for subsequent pushes.

## Limits of the evidence

These checks measure behavior on the tested examples. Free text can still identify people through spelling variants, rare histories or combinations of facts. Reviewers can make incorrect decisions. Existing identifiers, especially those with short or common values, can resemble clinical measurements. The confirmation applies to one occurrence in one version.

Sentence boundaries and context are heuristic. Verify negation, temporality, attribution and completeness against the source. Validate every local template, language, connector and OCR setup before clinical use. A clean synthetic run cannot establish anonymity, legal authority, causality or real-world detection rates.

Treat the staging directory as private. Fingerprints detect accidental candidate changes. Anyone able to rewrite both the candidate and the audit can also recompute a fingerprint. Use local access controls and hospital-managed change records. Only release datasets under a documented, purpose-specific approval.
