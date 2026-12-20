# Invitation to independently evaluate Wardnote

**Protocol v1 · draft for agreement · synthetic replication open.** We welcome clinical informatics teams, bilingual reviewers, patient privacy specialists and researchers who did not develop Wardnote. A fresh verification of the released benchmark and a separately designed challenge set would both be useful.

[Volunteer or share a non-sensitive replication result](https://github.com/ashwin5297/Wardnote-/issues/new?template=replication.yml). Use a GitHub handle and public aggregate information only. Do not submit records, credentials, names, logs or site information. Report a possible safety or privacy problem through the [private reporting process](../SECURITY.md).

No external partner, agreement, ethics approval or pilot result is represented here. A public response does not confer authority to process records.

## A. Repeat a published result

1. Independently obtain the [tagged release](https://github.com/ashwin5297/Wardnote-/releases/tag/v0.12.0). Record the commit, operating system, Python and dependency versions. Declare links to the maintainers or funding and who performed the analysis.
2. Follow the [benchmark instructions](benchmark.md) in a fresh environment. Run twice, compare the complete aggregate JSON and all three digests against the [snapshot](../src/benchmarks/v1/expected.json). Record failed or skipped commands and any deviations. Do not change the answer key.
3. Report overall and suite counts including misses, unblocked proposals with clues, lost clinical phrases, unexpected holds and scripted failures. Distinguish exact reproduction from an independent estimate on new material. Publish negative results under the same rules as positive ones.

## B. Test unseen fictional material

Before reviewing any outputs, the independent lead and clinical and privacy reviewers should agree and date a protocol. Keep the challenge set hidden from developers until scores are locked. Record all deviations.

- **Scope and sampling.** Choose target scripts, template families and realistic qualities of text. Prespecify number of distinct templates and cases per stratum, rationale for sample size and precision, all exclusions and the target population. Include negative controls, OCR-like errors, conflicting chart numbers, repeated values, names in different scripts, rare combinations across sentences, dose changes and negations. Construct notes from scratch. Separate actual scan testing from text testing.
- **Reference labels.** Two qualified reviewers independently mark source occurrences that must disappear and clinical content that must remain. Resolve disagreements with a third reviewer before scoring. Record disagreement counts and unresolved exclusions. Freeze labels and versions. Do not give the answer key to reviewers testing the UI.
- **Runs.** Measure automatic output first. For an independent human-review arm, use separate reviewers with hospital mode on and fictional inputs only. Assign cases in a recorded randomized order. Collect the final proposed text, review time, skipped notes and errors locally. Score blinded to reviewer identity. Keep scripted replay separate. The bundled CLI does not measure human performance.
- **Analysis.** Use the [span and note definitions](benchmark.md) and report counts and denominators by prespecified language, template and risk type. Include withheld and failed imports in the flow counts. Report lost critical facts, false masks on controls, reviewer misses, disagreement and median review time. Prespecify uncertainty analysis accounting for correlated templates. Do not infer low risk from zero observed events.
- **Safety stops.** Halt the affected arm for an unintended transfer, unexpected real content, approval bypass, wrong-patient linkage, residual direct identifier in a reviewed release or changed critical clinical meaning. Escalate, investigate, remediate and repeat on fresh cases before reconsideration. Publish methods, limitations and safe aggregate outcomes including failures. Never suppress adverse findings to protect a release.

## C. Gate for any future site pilot

**No patient pilot is authorized by this repository.** Start with the two synthetic stages. Any subsequent site study requires a separate locally approved protocol. Record the following in the institution's controlled system, never in a public issue or PR.

- [ ] Protocol ID, version, dates, sponsor, independent lead, advisory roles and conflicts recorded. Named clinical, privacy and security leads agree on responsibility and stop authority.
- [ ] Site-specific purpose, legal basis, necessary consent or waiver, ethics determination, data minimization, retention, deletion and access list documented. Obtain all required signatures and expiry dates.
- [ ] Sample plan, exclusion log, primary endpoints, minimum acceptable performance, confidence criteria, adverse-event escalation and withdrawal criteria agreed **before** enrollment. Justify the thresholds for the specific use.
- [ ] Approved isolated device, tested incident route, access logging and rollback exercise complete. External AI, public uploads, live care decisions and training excluded. Keep records on site. Operate in shadow mode, with independent comparison of every proposed output and no onward release.
- [ ] Approve a disclosure review plan. Report only cleared aggregates. Suppress small cells and complementary totals that allow reconstruction. Use the site's minimum group size or ten, whichever is larger, and apply stricter restrictions for rare groups. Keep identifiers, narratives, dates and case files local.
- [ ] Record the sponsor's signed start or no-go decision and the clinical, privacy and security sign-offs. Missing approval means no start. At close, reconcile all copies, document incidents, certify disposition, publish approved methods and findings and make a separate decision on any future use.

[Roles and threats](safety.md) · [Current evidence](safety-evidence.md)
