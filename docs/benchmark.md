# Reproduce the synthetic text benchmark

**Question.** Which labelled source occurrences does Wardnote remove or preserve by itself, and which need a scripted correction? This small, public dataset tests known behavior. It is unsuitable for estimating performance on unseen hospital records.

## Run v1 on a laptop

Use the [v0.12.0 archive](https://github.com/ashwin5297/Wardnote-/archive/refs/tags/v0.12.0.zip) and a fresh, activated Python 3.10 or 3.12 environment. For a Git checkout record `git rev-parse HEAD`. Install once from a trusted package source. The remaining commands run locally.

```sh
python -m pip install -r requirements.txt
python -m pip check
python app.py benchmark --validate-only
python app.py benchmark --check
python app.py benchmark --json --check
```

With an installed package, use `hospital-deid benchmark --check` from any directory. No UI server, credential, model, OCR engine, AI service or site dictionary is needed. The runner calls the review code in process, creates no candidate files and emits counts to stdout. The bundled report also contains SHA-256 digests of the parsed schema, ordered cases and ordered per-case score dictionaries. Each digest uses compact key-sorted JSON with Unicode encoded as UTF-8. The expected [aggregate JSON](../src/benchmarks/v1/expected.json) contains no timings or system paths.

Exit code **0** means the requested checks passed. **1** means an unexpected initial status, failed scripted outcome or a difference from the frozen snapshot under `--check`. **2** means usage, input, schema or replay failure. Check the exit code even when JSON was printed. A known initial miss is part of the baseline and remains visible in a successful run.

## Data and annotation rules

- [Cases](../src/benchmarks/v1/cases.jsonl) are handwritten synthetic text. Eleven come from [site examples](../examples/synthetic-site.jsonl), 15 from [hospital examples](../examples/synthetic-hospital.jsonl), ten from [parallel language examples](../examples/synthetic-languages.jsonl) and six add repeated occurrences, an OCR-like typo, mixed script, non-BMP character offsets and distinctive events or landmarks. The templates are related and known to developers. Labels reflect project choices, without independent adjudication.
- For local extensions, make a **new, invented** UTF-8 JSONL file outside the repository. Follow the [v1 schema](../src/benchmarks/v1/schema.json). Use one unique note and case ID per line, LF inside notes, `synthetic: true` and an expected first-pass state of `blocked` or `unreviewed`. The flag is a declaration. A schema cannot prove that a record is fictional.
- `sensitive` and `clinical` each list non-overlapping source occurrences. Each `start` is a zero-based Python Unicode code point index. The source slice must exactly equal `value`. Label each occurrence separately, including the first 500 in `UHID: 500` and the later dose within the medication phrase. The field label itself may remain visible.
- `confirm_clinical` lists exact ambiguous spans that must be preserved within clinical phrases. For other questions the scripted choice is mask. `review_edits` lists ordered, unique, exact sensitive phrases and a permitted replacement action. Unmatched, ambiguous or stale edits stop the run. The fixed English replacement menu is used even for non-English fixtures. The benchmark measures occurrence removal, not quality of translation or clinical suitability of the inserted wording.
- Test with `python app.py benchmark --cases invented.jsonl --validate-only`, then `python app.py benchmark --cases invented.jsonl --json`. Limit 1,000 rows, 4 MiB and 8,000 characters per note. Custom results omit digests. Keep all local results private unless specifically cleared for publication. `--check` is reserved for the bundled dataset.

## Measurement

The [runner](../src/benchmark.py) uses `Scrubber()` in tag mode without added places, optional NER, date shifting, surrogates or structured identity columns. It inspects each source with `inspect_record`, then replays decisions and position-specific edits through `revised_record`. It verifies the proposal against the source fragments and tracks source positions through edits. An inserted tag or generalization has no source positions. No comparison token or export is requested.

| Quantity | Definition |
|---|---|
| Fully masked | Labelled sensitive occurrences with **no** source characters surviving, divided by all labelled sensitive occurrences. A partial mask fails the occurrence. |
| Clinical intact | Labelled clinical occurrences retaining every original character, divided by all labelled clinical occurrences. A missing token fails the whole phrase. |
| Notes with gaps | Notes with at least one incomplete sensitive mask, out of all notes. |
| Candidates with gaps | Notes with a gap and an initial candidate, out of all initial candidates. Candidates are unreviewed. |
| Holds and questions | Count of blocked notes, expected blocked notes and individual review questions. Multiple questions can apply to one note. |
| Unexpected status | Initial block flag differs from the annotated expectation, or a quality issue prevents evaluation. |
| Scripted failures | After replay, any missed target, lost clinical phrase, missing confirmation question, remaining hold, quality issue or absence of an unreviewed candidate counts once per note. |

All overall span counts pool occurrences, giving more weight to notes with more annotations. The same definitions apply before and after scripted edits. Over-redaction outside the clinical labels, unannotated details, the meaning of replacements and re-identification by linkage are unmeasured. These are neither confidence bounds nor estimates of real-world precision. See [the results and caveats](safety-evidence.md).

## Release criteria

Require zero unexpected statuses and zero scripted failures, unchanged reviewed v1 results on both Python versions, two identical reports per job, successful offline and regression checks and no unexplained skipped safety checks. Investigate drift even when totals improve. Explain any change in scores and keep historical results accessible by tag. The next evidence step is [independent replication and a held-out study](evaluation.md).
