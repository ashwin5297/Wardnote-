# Clinical workflows in Wardnote 0.12.1

**Demo only. Use fictional records.** Start with the included examples. The worklist shows original text and identifiers. For imports, the demo asks you to confirm every record is fictional. That confirmation relies on you. The app cannot determine whether an imported note is real.

Assignments, comparisons, acknowledgments and history exist only in this tab. Closing, clearing or reloading it loses them. Keep real tasks in the authoritative hospital system.

**Urgent concerns require immediate action through your hospital’s established channels.** No patient monitor, lab feed, clinical scoring system, paging or shared task service is connected. Do not wait for a reminder. The tab cannot establish that a result is safe or a patient is ready for discharge.

![Synthetic clinical workspace with open work across records and a separate review of a corrected report](images/clinical-workflows.png)

## Try the fictional shift

1. Follow the [laptop setup](../README.md#quick-start) and run `python app.py ui --hospital-mode`. Open [the local app](http://127.0.0.1:8765) and select **Clinical workflows**. The green **Synthetic examples** label distinguishes fictional records.
2. Open **Priority review** and select the amended report. Click its **Line** link and check the surrounding text. The original contains identifiers.
3. Use **Assign & review** to set a team, next action and local deadline. **Save assignment** leaves the report open. Wardnote cannot contact the assignee. Contact them through normal hospital channels.
4. Try **Verify identity** with the fictional ID `DEMO-2048` and name `Meera Patil`. The first example has a facility heading of `JJ Hospital`. Leave the issuing facility blank if you cannot independently establish it. You can still explore one record.
5. On the amended report, enter a fictional outcome and confirm the check. Choose **Mark available**. Open **Update** again and document the review with **Mark reviewed**. Follow-up remains open until **Mark action recorded**.
6. Try changing the sample accession in **Identity & samples**. A mismatch puts the record on hold. Check the review desk and confirm the approval button is disabled. Resolve the discrepancy at its source before documenting a recheck.
7. Open **Handover** to see missing ownership and work still due. Use the hospital system for the actual transfer. Clear the session when finished.

## Check two hospitals with the same local number

1. In a fresh session, import these two fictional notes separately. For each one, open **Clinical workflows**, confirm the records are fictional and use **Verify identity**. Enter the ID, full name and the corresponding issuing facility from your fictional exercise.

```text
Facility: North Hospital
Patient name: Fiction Example
MRN: EX-09
Outside report: oral fluids continued. No fever at review.
```

```text
Facility: South Hospital
Patient name: Fiction Example
MRN: EX-09
IHC pending
Pathology: Immunohistochemistry not yet performed
```

2. Open **Records**. Even after two identity checks the other record stays separate. Searching across records can locate a document. The other record's matching lines and treatment history stay hidden until the pair is verified. **Open record** switches to that record individually.
3. A missing issuer prevents comparison. Enter the facility that issued the ID. A referral or filename cannot establish the issuer. Recognized facility headings can flag discrepancies. They cannot establish who issued an MRN. For structured imports, verify the issuer independently. Wardnote does not establish identity from FHIR or HL7 namespaces. A conflicting heading requires correction or a new import.
4. **Verify record pair** requires both identities and matching full names. Local numbers must agree within one issuer. For different hospitals or a missing source facility heading, the demo requires an external patient index key from each independent lookup. Try two different fictional keys. No history is shown. Only if a simulated index confirms the match, try the same shared key, such as `SYN-INDEX-284`, and confirm the exact pair. A local MRN alone is insufficient. The tool cannot query a registry, validate the evidence or authenticate a reviewer. Leave the records separate if there is doubt.
5. **Compare treatment history** is now available for this pair only. The comparison does not merge charts or transfer tasks, approvals or specimen checks. Keys are discarded when the dialog closes. **Remove comparison**, a new identity check or a hold cancels access to the comparison. Resolving a hold requires a new pair check.

## Verify IHC and follow a correction

In the South Hospital example, open **Results**. Both immunohistochemistry lines are unverified cues. They might refer to the same order. Check each original line. Wardnote cannot establish that a test was performed or that a report exists.

- **Needs verification** applies to detected lines, manual result entries and amendments. **Save assignment** leaves the status unchanged. Open unverified results prevent handover and discharge sign-off.
- After checking identity and the simulated lab system, document the outcome and choose **Mark pending** or **Mark available**. Availability alone does not acknowledge a priority finding. Review and follow-up are separate steps.
- Use **Record amendment** on the current report only. Check the correct patient, report and accession before confirming which version it replaces. The old version moves to **Superseded reports** with its history. It leaves all open queues, overdue counts and handover pins. **View superseded report** shows the preceding version. A later amendment must replace the latest version.
- The correction starts unassigned, with priority and a new verification requirement. It inherits no owner, deadline or acknowledgment. Earlier handover or plan confirmations must be checked again. Independent lines or files are never automatically linked as versions. Review duplicates and cancellations manually.

## Ten workflows

| View | How to use it |
| --- | --- |
| Records | Import outside documents or supported [hospital exports](regional-hims.md). Search all records in this session. Track an outside report from request to receipt and history review. Verify the issuing facilities and the exact pair before comparing history. Records and tasks stay separate. |
| Results | Review pending tests, available reports, critical wording and amendments. Check the authoritative result, document required notification and record the follow-up separately. New reports must be imported or entered manually. |
| Handover | Use the situation, background, assessment and recommendation (SBAR) form. Review pinned lines, medicines, allergies, observations and open work together. Record separate outgoing and receiving staff and confirm read-back. |
| Medicines | Record verified allergies and reactions. Enter one row per medicine with home, admission and discharge regimens. Include dose, route and frequency. Different wording is highlighted. Document a reviewer and rationale. Changing allergy history reopens medicine checks. |
| Observations | Enter time-stamped pulse, respiratory rate, oxygen saturation, blood pressure and temperature as available. The table shows arithmetic changes from the prior set. Each entry opens a follow-up task. Mark concerns as priority and escalate directly. No threshold or diagnosis is inferred. |
| Tests & consults | Record the destination and request date. Follow each request through scheduling, performance and review of the response. Update the owner and review time when responsibility changes. |
| Identity & samples | Check the patient ID, full name, order, label and available result. Compare matching accession schemes only. A discrepancy or conflicting accession requires verification with the responsible service. Never relabel a sample based on this tool. |
| Chart digest | Search complete original lines. Exact repeats after trimming are counted. Open the original to check different dates and contexts. Pin a line to handover or create a tracked item without retyping it. |
| Discharge plan | Check medication changes, warning signs, where to get help, the follow-up appointment and who will contact the patient about pending results. Verify medicine lists and document teach-back. This records a local review only. |
| Infection control | Record transmission precautions, receiving team, device location or indication and next review. After communication, a reassessed device or precaution stays on handover until staff explicitly confirm removal or discontinuation. |

## What the status means

- **All open**, **Priority review**, **Overdue** and **Unassigned** span all records. The left-hand list and handover apply to the selected record. Check each related encounter separately. The clock uses local device time. Counters refresh while the workspace is visible and may be delayed by browser suspension, open forms or searches.
- Source cues use limited English patterns and a few additional labels. They can miss findings, include negations or reflect an earlier stage. Inspect every original, including images and amended documents. A zero count never establishes that no work remains. Use **Not applicable** only for a verified false cue, duplicate or cancellation. Record who checked and why.
- A local identity hold blocks completion, handover and discharge checks. It clears previous review-desk approvals for that record in this tab. Resolving the hold does not restore approvals. The local check cannot verify identity against a hospital registry. Conflicting records should be corrected and reimported.
- Handover requires a verified identity, an owner, action and review time for every open item, and a documented response to each priority concern. Plan review also requires the allergy check, no unresolved medicine rows and no open priority or overdue work. Subsequent clinical changes or newly overdue work make prior confirmations stale.

## Privacy and scope

The workspace displays **private originals**. Redacting the research dataset leaves the original unchanged. Staff can inspect original names, dates, identifiers and file titles. Open the tab only in a private, authorized environment. Use an encrypted laptop and a managed browser. Workflow actions do not send staff entries to the server, AI, training datasets, pharma exports or the de-identification audit. The local activity list is temporary and cannot serve as an audit trail.

Only this tab sees the entries. The workflow has no durable storage, background service, cross-device synchronization or authenticated electronic sign-off. Record decisions, escalation, notifications and ownership in the hospital system before leaving. Reloading, closing, clearing or losing the tab discards the entries. The first import replaces the built-in examples. The existing [privacy and storage controls](user-guide.md#protect-local-copies) still apply.

The workflow uses English controls independently of the ten final privacy review languages. The [browser tests](../tests/test_workflows.py) use synthetic data. Before any clinical deployment, have qualified clinical, safety and privacy teams evaluate local templates, policies, workflows, missed events and false positives.
