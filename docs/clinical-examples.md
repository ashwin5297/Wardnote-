# From a clinical note to a reviewed dataset

[Wardnote](../README.md) · [Try it on your laptop](../README.md#quick-start) · [View the two synthetic records](../examples/synthetic-pharma.jsonl)

These examples show what a reviewer can export from two invented records. You can read the results here without installing Wardnote or connecting to a hospital system.

## Clinical note de-identification

The first note includes a name, hospital ID and admission date. A reviewer needs to keep the medicine, route, dose, frequency and reported outcome.

| Field | Original | After masking |
| --- | --- | --- |
| Name | Fiction Example | `<PERSON>` |
| UHID | SYN-101 | `<UHID>` |
| Admission | 02/05/2025 | `<DATE>` |

**The clinical narrative stays intact.**

> The patient received metformin 500 mg orally twice daily for diabetes. No adverse reactions were reported. Symptoms improved at follow-up.

In **Compare & approve**, check the identifiers and the clinical narrative against the source. If Wardnote missed a name or location, use **Redact text** and compare again. [See how to resolve an ambiguous value](../README.md#try-a-review).

## Medication evidence

The second note describes a rash after amoxicillin was started. The author explicitly says the relationship was uncertain. A reviewer who keeps only “a rash was reported” would lose that qualification.

In **Pharma research**, a reviewer selected these four complete sentences from the second note.

| Field | Approved quotation |
| --- | --- |
| Medication | Amoxicillin was started for a dental infection. |
| Reported event | A rash was reported but its relationship to treatment was uncertain. |
| Treatment change | The medication was stopped. |
| Outcome | The rash resolved during observation. |

The CSV below contains those selections. The record number identifies a position in the review queue. The quoted sentences alone cannot establish that the medicine caused the rash.

```csv
record,field,evidence
2,medications,Amoxicillin was started for a dental infection.
2,reported_events,A rash was reported but its relationship to treatment was uncertain.
2,treatment_changes,The medication was stopped.
2,outcomes,The rash resolved during observation.
```

## MedGemma training example

For **AI training → Generate clinical notes**, Wardnote pairs a writing instruction with the full approved text of the first record. Each JSONL line is one training example. Here is that line expanded for readability.

```json
{
  "conversations": [
    {
      "role": "user",
      "content": "Write an example clinical note in discharge-summary style."
    },
    {
      "role": "assistant",
      "content": "Name: <PERSON>\nUHID: <UHID>\nAdmission: <DATE>\nThe patient received metformin 500 mg orally twice daily for diabetes. No adverse reactions were reported. Symptoms improved at follow-up."
    }
  ]
}
```

This export stays local. You choose the training framework and tokenizer. For a model that extracts facts, choose **Extract clinical facts** or **Extract medication evidence** and review the answer quotations separately. [Training formats and terminal commands](user-guide.md#try-it-with-the-synthetic-visits)

## Reproduce these examples

1. [Start Wardnote](../README.md#quick-start) and import `examples/synthetic-pharma.jsonl`. Keep the original record order.
2. Choose **Pharma research** and compare the second note. Approve the record, open **Review evidence**, select the four quotations above in their corresponding fields and choose **Approve for research**. Export CSV.
3. Switch to **AI training → Generate clinical notes**. Compare and approve the first note for that task, then choose **Export JSONL**.

The two tasks require separate approvals. External AI can stay disabled throughout. Before considering patient records, [validate local templates](user-guide.md#test-local-templates) and [review the safeguards](../README.md#before-using-real-data).
