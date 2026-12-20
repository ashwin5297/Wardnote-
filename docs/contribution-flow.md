# Contributing a synthetic test or fix

Use an invented example written from scratch. Changing a name in a chart is insufficient. Keep local dictionaries, real forms, screenshots, logs, credentials and working folders outside the checkout. Never commit patient data, even in a private branch. [Report a safety or security concern privately](../SECURITY.md).

1. For routine bugs, open a [synthetic issue](https://github.com/ashwin5297/Wardnote-/issues/new?template=synthetic.yml) with a public case ID or a fictional example, version and expected behavior. For independent evaluation use the [replication invitation](evaluation.md).
2. Create a branch from current main. Reproduce the problem in a focused test before changing code. Include a nearby counterexample, such as a repeated chart number and a dose. Preserve uncertainty, chronology and negation. For a UI change check laptop and mobile layouts.
3. Start with a clean Python 3.10 or 3.12 virtual environment. Install Tesseract and English, Hindi and Marathi language data for OCR tests. Run the following from the repository root.

```sh
python -m pip install ".[test,ner]" playwright
python -m playwright install chromium
python -m pip check
python app.py benchmark --validate-only
python app.py benchmark --check
python check_offline.py
python check_forms.py
python check_forms.py --site-cases examples/synthetic-site.jsonl
python check_forms.py --site-cases examples/synthetic-hospital.jsonl
python check_forms.py --site-cases examples/synthetic-languages.jsonl
python -m pytest -q -ra
git diff --check
```

4. Review staged files and the whole branch history before publishing. Run `git diff --cached --check` and `git diff --cached`. Check new files are intentional. Preserve the restrictive ignore list. Never force-add a data folder.
5. Open a focused PR with aggregate results, skips, limitations and rollback steps. Public CI runs contributor code. Use synthetic inputs and no credentials or live services. Maintainers should request a second reviewer for safety-sensitive changes and wait for both CI jobs. A passing test does not authorize deployment.

Keep v1 annotations frozen. Submit new cases as separate tests or a proposed new dataset version. If a detector improvement changes v1 scores, explain each changed occurrence, compare both releases and obtain review before updating the expected **scores** and evidence together. Never relabel a failure to pass a check. Changes to scoring semantics require a new benchmark version.

[Methods and limitations](benchmark.md) · [Release evidence](safety-evidence.md)
