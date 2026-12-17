# Wardnote 0.9.0 review and sharing changes

**Prepare a fresh batch from the originals.** Earlier formats lack the source fingerprints needed for this release. Previously exported files and shared messages remain wherever they were saved or sent.

## Changes since 0.8.1

| Finding | Change | What a reviewer should check |
| --- | --- | --- |
| Unlabelled names and identifying age and occupation combinations could survive automatically. | New rules flag some uppercase, lowercase and Devanagari names and some potentially identifying ages and descriptions. Every eligible record remains unreviewed until a source comparison is confirmed for the task. | Read the complete source and output. Validate local spellings, scripts and rare histories. Check that clinical details were preserved. |
| The built-in Copy button worked before approval. | Copy now uses the same readiness check as export. Research Copy includes only approved evidence and record information. Changing masks or decisions clears approvals. | The operating system can still capture selected text or screenshots. Use a private workstation. |
| A provider preview could contain the whole reviewed record. | External destinations start disabled. Enabled destinations require record approval, explicit passage selection, a new local check and confirmation of the exact message. Selecting every passage is blocked. | Check authorization for the specific recipient and account. Keep denials, uncertainty and medication context together. Use local review when context requires the full note. |
| Local copies could outlast the review. | Plain text stays in memory during browser import. The server accepts a private temporary directory. Staged JSONL contains unreviewed text. The interface and terminal describe persistent copies. | Protect storage, clipboard history, downloads, terminal logs, staging files and provider copies. Apply the institution's retention policy. |

## Terminal migration

Supply the same original source during preparation and review. Terminal review checks the extracted narrative and its imported identity fields before displaying a comparison. Type `COMPARED` only after checking both texts, then `APPROVE` for each record to include. A source mismatch aborts publication of the batch. The comparison checks extracted data. Review original scans and PDF pixels separately.

```sh
python app.py prepare examples/synthetic.jsonl demo-review
python app.py review demo-review demo-reviewed.jsonl --source examples/synthetic.jsonl
```

## Reproduce the checks

Follow the [test setup](user-guide.md#run-the-tests) and [synthetic template instructions](user-guide.md#test-local-templates). The suite exercises comparison, approval, clipboard access, passage selection, simulated provider requests, temporary files and changed source records. The [automated checks](https://github.com/ashwin5297/Wardnote-/actions/workflows/tests.yml) include the 960 form layouts and five site examples.

These are synthetic regression checks. Hospital-specific accuracy, live integrations and release authority require separate evaluation. Source fingerprints help detect accidental changes. Anyone who controls the laptop can alter local files or bypass the application. Wardnote cannot verify disk encryption, reviewer judgement or a provider's data handling.
