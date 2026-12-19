# Wardnote 0.10.1

**Reimport originals before release.** Review format 7 rejects staged batches from 0.10.0 and earlier. Check any previously exported files, prompts and datasets separately. Installing this update cannot recall earlier copies.

## Findings from invented records

| Earlier behavior | What to verify now |
| --- | --- |
| A chart number such as `DEMO–8829` could leave the digits visible. Brackets, nonbreaking spaces and full-width separators could also interrupt detection. | Check the whole identifier, including repeated mentions. Matching now recognizes additional separators using the original text positions. |
| A dose or blood pressure reading next to a phone or chart number could disappear with the number. | Confirm each ambiguous value locally, including values like `1.5 mg` and `120/80 mmHg`. The identifier stays masked. Review all repeated doses, units, negations and intervals against the original. |
| Changing the review language left important decisions and match messages in English. | Choose a language before resolving a record. Check the masking, clinical-value and approval controls in that language. |

The [illustrated guides](../README.md#illustrated-guides) cover ten languages with fictional notes you can test. Automation still misses unusual formats and identifying stories. Site-specific testing and authorized review remain necessary. The language options do not translate the source text. Some interface text remains in English.

[Identifier regression tests](../tests/test_identifier_formats.py) · [Hospital mode](user-guide.md#hospital-mode) · [Previous release](release-0.10.md)
