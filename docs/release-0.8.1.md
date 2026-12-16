# Wardnote 0.8.1 audit and verification

**Reimport the original records locally.** Batches created by 0.8.0 and earlier lack the current checks. Wardnote requires review format 3 and a matching candidate fingerprint. Prepare a new folder, confirm ambiguous values and review each record again. Revisit earlier downloads, AI messages and training datasets separately. This update cannot recall material already shared.

## Findings and repairs

| What went wrong | What changed | What to verify locally |
| --- | --- | --- |
| A label on one line and its value on the next could expose a patient name, birth date or ID. Adjacent columns could also break recognition. | The detector recognizes wrapped values, blank OCR lines and common adjacent fields. It stops on an unclear column after a wrapped label. Repeated national IDs receive additional masks. | Check the source against the cleaned text, especially after OCR. Separate ambiguous columns and import again. |
| A known accented name could reappear in a different Unicode encoding. | Matching checks composed and decomposed forms and keeps the original offsets for review, manual masks and PDF blackout. | Check alternate spellings and scripts manually. |
| A drug or test name could be treated as the patient's name. Matching individual words then removed terms such as mg elsewhere. | Recognized clinical name labels preserve the value. Medication suggestions include generic and brand fields. A dose line can end before an unrelated follow-up instruction. | Verify the product, amount, units, timing and any denial of adverse effects. |
| A clinical decision could affect more text than intended. | A patient status decision covers the matched word. Confirming one dose leaves the matching chart number masked. | Resolve each occurrence separately in the browser or with the terminal's `--resolve` option. |
| One note could contain conflicting chart numbers. A FHIR narrative could hide an unusable resource or a subject mismatch. | Conflicting repeated chart IDs in the same recognized category stop import. Document section links must resolve locally. The importer checks linked status and patient references even when a section has text. | Split mixed charts and obtain complete, current documents. |
| Details from an embedded FHIR Patient could be missed. A structured result could be reduced to its comment. | Local contained subjects must identify a unique Patient. Its details help mask the narrative. Direct Observation text import rejects structured results that would lose information. | Export a complete report with measurements, units and reference ranges. |
| A repeated JSON key could silently replace an earlier field. | The reader rejects duplicate keys, including nested ones, in record inputs, review files and AI responses. | Correct the original export or request a new response. |

## Reproduce the checks

Use an isolated checkout and synthetic inputs. From the extracted directory with a Python 3.10+ virtual environment active, run the following commands.

```sh
python -m pip install -r requirements.txt
python check_offline.py
python check_forms.py
```

The first check uses temporary files to exercise the local workflow and watch for Python socket operations. The second combines six name labels, eight ID formats, four line layouts and five column separators. It checks the cleaned note, conversational training candidate and local AI preview for each layout. Both use synthetic inputs and need no AI credentials.

For the full suite, install the test and NER extras, Playwright Chromium and Tesseract with English language data as described in the README. Run `python -m pytest -q -ra` and check for skipped tests.

## Verification results

The baseline was commit `bddd64f` with 161 tests. This release adds 97 regression cases. The browser and terminal test compares actual JSONL output and checks the local AI preview. The PDF test examines rendered pixels over the name and chart number and verifies that medication text stays visible.

| Check | Result on Linux with Python 3.12 |
| --- | --- |
| Three consecutive pytest runs | 258 passed in each, zero skipped. Each reported one AnyIO warning about an upcoming pytest API change. |
| Clean installation in each round | Built a wheel and installed it in a new environment from local dependencies. Dependency checks, bundled assets, JavaScript syntax and command-line entry points passed. |
| Offline verification in each round | No external requests observed during the monitored workflows. Local HL7 import, browser review, research exports, training JSONL and the AI preview passed. |
| Supplemental form check | All 960 combinations preserved the medication, dose and denial and excluded both synthetic name components and the supplied ID. |

The form combinations are a separate check from the pytest count. The [GitHub Actions workflow](https://github.com/ashwin5297/Wardnote-/actions/workflows/tests.yml) runs both checks and installs English OCR support for the synthetic report test.

## Boundaries

All checks used synthetic data. The local tests used simulated hospital and AI responses. They establish behavior for selected examples on Linux. No live hospital, hosted AI service, Windows or macOS installation was verified. Synthetic results cannot establish a population-wide detection rate, anonymity or permission to train a model. Unlabelled text, rare conditions, combinations of attributes and unfamiliar layouts can identify people. Have authorized reviewers validate each site's templates, languages, evidence and release process before using real records.
