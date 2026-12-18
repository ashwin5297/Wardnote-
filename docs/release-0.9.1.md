# Wardnote 0.9.1 privacy update

**Import the original records again.** Review format 5 rejects earlier batches. Check existing exports, training datasets and previously shared messages for identifying job titles. Updating the app cannot recall a copy.

## Why this changed

Version 0.9.0 recognized a job after an age in some sentence patterns. A title at the end of a sentence, after a gender description or in a separate occupation field could survive the age decision. The updated rules look for job titles independently and check repeated text. They also use occupation values from standard CSV and JSONL records when those values appear in the note.

## Review controls

- [Age and occupation decisions](user-guide.md#review-age-and-occupation) are separate. An identified occupation must be masked. Possible clinical descriptions still need an individual decision. A record stays blocked while findings remain unresolved.
- Reviewers must confirm their authority and compare the record with its source for each task. The hospital remains responsible for verifying identities and controlling access.
- [Direct terminal review](user-guide.md#review-without-a-staging-batch) avoids unreviewed files. The browser accepts `--no-clipboard` to disable built-in copying and manual chat sharing. [Protect remaining copies](user-guide.md#protect-local-copies).

## What to test locally

Use [synthetic versions of your forms](user-guide.md#test-local-templates) to check for missed job titles and false matches involving symptoms, temperatures, medication doses and care teams. The bundled examples cover selected English wording and multilingual field labels. They cannot establish clinical accuracy at a hospital or guarantee anonymity.

[Previous review and sharing changes](release-0.9.md)
