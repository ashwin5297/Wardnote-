# Intended use and threat model

Wardnote helps an authorized reviewer on a private laptop inspect imported clinical text, find possible identifiers and prepare a task-specific draft. It can organize local workflow reminders and quote evidence for later review. Treat inputs, proposals, outputs, audit files, prompts and reviewer choices as sensitive. A combination of ordinary facts can identify a person even after direct identifiers are removed.

**Keep clinical decisions in the hospital's approved systems.** Wardnote cannot verify identity, guarantee anonymity, establish permission to train a model, detect deterioration reliably, acknowledge a result in the hospital chart, issue a clinical alert or transfer responsibility for care. A countdown in a browser stops being useful when the tab closes. Never depend on it for timely patient care.

## Data boundaries

A local browser talks to a loopback Python process. A reviewer may also use the terminal. Ordinary local text review needs no remote service. Reading a configured FHIR endpoint contacts that system. Outside hospital mode, explicitly enabled AI or a manual paste can transfer text outside the laptop. Installation, OS services, browser extensions and backup software have separate network access.

Assume a trusted reviewer and managed device. Localhost is not user authentication or isolation from other local software. The app does not secure a compromised laptop, enforce staff identities, encrypt files, erase historical copies or prevent manual photography or copying. Never expose the server through a public bind, tunnel, remote proxy or shared kiosk.

| Threat or mistake | Controls and remaining work |
|---|---|
| A missed name, small community, rare job or public event permits linkage | Compare each revision with the source, read across sentences, generalize unnecessary clues and withhold uncertain rows. Site-specific review remains necessary even when the automated check is quiet. |
| A mask removes a dose or negation, or the wrong chart is selected | Resolve each ambiguous occurrence locally. Check identity in the authoritative record and independently verify doses, dates, chronology and meaning. Refer discrepancies to the accountable clinician. |
| A scan, attachment or untrusted document has misleading text or active content | Use trusted sources, current parsers and protected storage. Inspect extraction against the original. Text approval never releases a PDF. Treat model output and document instructions as untrusted. |
| Data leaves through a browser, provider or extension | Use `python app.py ui --hospital-mode`, managed profiles, local dictionaries and institution-enforced network controls. Disable cloud translation, spellchecking, sync and unapproved extensions. Browser hints are advisory. Hospital mode disables built-in copying and external AI. |
| A local process, bystander or shared workstation reads source text | Use a single authorized account on a locked, encrypted device. Protect the screen, terminal history, clipboard and temporary storage. Stop the process at the end of review. |
| A stale export, staging file, crash dump or trained model preserves clues | Minimize copies and use approved encrypted, non-syncing directories. Inventory recipients, apply retention schedules and recheck changes. Session clearing cannot revoke existing files, backups, provider retention or training. |
| Credentials, a real form or incident details land in Git or CI | Review the full diff and history. Keep credentials and site files outside the repository. Only invented fixtures belong in public tests. Use the [reporting policy](../SECURITY.md) if something goes wrong. |
| A known test result is mistaken for clinical evidence | Keep evaluation independent, freeze versions, publish failures and denominators and repeat local validation when templates, OCR, review policy or software change. |

## Who must decide

These are responsibilities for a prospective deployment. This project makes no claim that a hospital, advisory board or independent reviewer has signed on.

| Role | Decision or responsibility |
|---|---|
| Maintainer | Preserve provenance, reproduce failures, maintain tests and publish limitations and fixes. |
| Independent evaluation lead | Own sampling, preregistration, analysis, conflict declarations and publication even when results are unfavorable. |
| Clinical safety lead and bilingual reviewers | Check clinical meaning, relevant scripts, ambiguous cases and consequences of omissions. Stop unsafe workflows. |
| Privacy, legal and ethics leads | Determine lawful authority, purpose, retention, review requirements, local approvals and whether any disclosure is permissible. |
| Security and IT leads | Verify storage, browser policy, network isolation, audit controls, incident response and rollback. |
| Patient or community adviser | Challenge assumptions about local recognizability, acceptable use, communication and harms. |
| Accountable site sponsor | Document scope and sign or withhold a decision after reviewing the evidence and residual risks. |

For a concern, **pause affected use and follow the [sensitive reporting process](../SECURITY.md)**. For evaluation, use the [draft protocol](evaluation.md). Read the [known gaps](safety-evidence.md) before deciding whether a trial is justified.
