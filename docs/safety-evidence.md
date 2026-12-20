# Wardnote 0.12.0 safety and evidence summary

**Use Wardnote for local, supervised review. A proposed note can still identify someone.** No patients, hospital systems or hosted AI providers participated in this benchmark. These are project-run regression tests. No independent replication, clinical validation, site authorization or regulatory determination is claimed.

## What happened in 42 invented notes?

| Synthetic set | Notes | Sensitive spans removed automatically | Clinical spans intact automatically | Notes with clues remaining | Of those, proposals without a hold |
|---|---:|---:|---:|---:|---:|
| Site forms | 11 | 22 / 22 | 23 / 23 | 0 | 0 |
| Hospital notes | 15 | 31 / 44 | 41 / 45 | 9 | 4 |
| Multilingual forms | 10 | 70 / 80 | 20 / 20 | 10 | 0 |
| Additional challenges | 6 | 10 / 15 | 12 / 14 | 4 | 2 |
| **Total** | **42** | **133 / 161** | **96 / 102** | **23** | **6** |

**First pass.** Wardnote left at least one labelled clue in 23 notes. Of the 14 notes without an automatic hold, **6 still contained clues**. For example, a fictional home near a wind farm remained visible. In other notes an ID number was also a dose, or a phrase denying symptoms looked like a name. All 28 expected holds occurred. A hold can be triggered by one detail while a different clue remains visible.

**Scripted replay.** The runner answered 46 review questions with the fixture key and applied 28 specified edits. After replay, 161 of 161 targeted occurrences were removed and 102 of 102 selected clinical phrases survived. All 42 outputs remained unreviewed. The script knew the answers in advance. These counts cannot tell us how often actual reviewers would find the same clues, or whether other identifiers or clinical errors remain.

[Read the methods](benchmark.md) · [Inspect the scores](../src/benchmarks/v1/expected.json) · [Check the fictional notes and annotations](../src/benchmarks/v1/cases.jsonl)

## Changes for reviewers

- The initial browser view now says **Proposed text**. A location warning appears when a place cue is present, even if there is no automatic hold. Compare the whole note, including when no warning appears. These prompts do not remove locations.
- The local server suppresses unhandled request tracebacks that could contain private values. The page asks browsers to skip translation and spellchecking. Site administrators must still enforce browser, extension and storage policies.
- The CLI validates annotations and checks exact results against the bundled snapshot. The offline check exercises the benchmark. CI runs twice per Python version and checks the installed command separately.
- [Reporting instructions](../SECURITY.md), [contribution checks](contribution-flow.md) and a [draft independent protocol](evaluation.md) are included.

## How to interpret a green build

The [release checks](https://github.com/ashwin5297/Wardnote-/actions/workflows/tests.yml) also exercise 960 generated layouts, the three older fixture collections, browser interactions, fictional OCR scans and text-only release controls. Many cases overlap. Do not pool them into an accuracy claim. The offline check observes selected Python socket operations in one process. It cannot attest to the browser, extensions, OCR subprocesses, OS, providers or a complete deployment.

The 42-note benchmark covers local text in tag mode only. It provides no estimates for other languages, OCR extraction, unlabelled clues, PDF contents, adverse-event classification, patient matching, real-time clinical monitoring or model memorization. It does not measure care outcomes.

**Before any local evaluation**, read the [intended use and threat model](safety.md). Keep external AI and copying off, use protected storage, verify the original against every revised output and withhold uncertain records. Previous files are unchanged by this release. Keep blackout PDFs private. If rolling back, stop sharing and re-import from trusted originals under the approved version. Never reuse approvals across versions.
