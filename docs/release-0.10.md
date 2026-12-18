# Wardnote 0.10.0

**Import original records again.** Version 6 of the review format rejects batches from 0.9.1 and earlier. Updating the app cannot change files, backups, messages or training data already released.

## Before approval

**Could this still identify someone?** asks reviewers to check exact ages and dates, small places, rare jobs or diagnoses, and distinctive events across sentences. Select a phrase in the proposed text and choose a redaction or broader description. Check the revised text alongside the original. Edits and undo invalidate all task approvals and selected evidence for the record. The downloaded session audit records action types and reviewed tasks without copying the selected phrases. [Walk through the ferry-stop example](user-guide.md#review-combinations-of-details).

In both terminal workflows, use `EDIT` or `UNDO` at comparison. Type `COMPARED` to attest to authorization, all four checks and comparison of the current version. Type `APPROVE` to include it in the export. Skip any uncertain record.

## Hospital mode

Start `python app.py ui --hospital-mode`. This blocks external AI and built-in copying. A confirmation names each download and asks the reviewer to check protected storage. The browser controls the destination. Clearing the session leaves saved files and existing clipboard history behind. [Storage and limitations](user-guide.md#hospital-mode).

## Language coverage and validation

- [Ten review languages](user-guide.md#choose-a-language) include translated risk checks, generalization options, approval statements and hospital confirmations. Select image OCR separately. The source is never automatically translated.
- [Fifteen hospital-style cases](../examples/synthetic-hospital.jsonl) include OCR substitutions, mixed-language notes, clues across sentences and a chart number repeated as a dose. [Ten language cases](../examples/synthetic-languages.jsonl) cover multilingual forms. Each specifies what must disappear and what must stay.
- The test runner distinguishes automatic masking, simulated clinical decisions and final edits. Recognition of `UH1D` and `UHlD` chart labels is improved. Some damaged chart numbers stop OCR imports for correction.

Use only fictional examples to adapt the tests. Passing these checks cannot guarantee anonymity, language accuracy or fitness for training. An authorized reviewer must check each proposed release, including its clinical meaning and any combination of details across related records.
