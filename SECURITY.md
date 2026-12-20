# Reporting a safety, privacy or security concern

**Keep the details private.** Never send patient or staff information, even in a private report. Leave out source and output files, real examples, screen captures, logs, URLs with identifiers, access tokens, hospital names and local blocklists. Renaming a patient does not make an incident safe to publish.

## If people or records may be at risk

1. Pause the affected import, export, sharing or training run. Restrict access to any copies. For a care concern, contact the responsible clinical team through the hospital's usual process immediately.
2. Notify your organization's incident lead, privacy officer and security team using approved internal channels. Follow their evidence preservation, containment, credential rotation and notification instructions. Do not wait for GitHub.
3. Account for recipients, downloads, clipboard history, backups, provider copies and training artifacts. Clearing the tab cannot recall them. Do not destroy potential incident evidence without authorization.

## Contact the maintainers

Check [Wardnote's security page](https://github.com/ashwin5297/Wardnote-/security). If **Report a vulnerability** is available, use that private form. Check the destination is private before entering any details. Describe the affected release, feature, likely impact, expected behavior and a minimal **invented** reproduction. Include no clinical documents.

**If the private button is absent, there is no verified private GitHub intake.** Withhold details. You can [request a private channel](https://github.com/ashwin5297/Wardnote-/issues/new?template=contact.yml) using only the supplied generic title and checkbox. This request and your GitHub identity are public. If that fact is sensitive, use only your internal process. Do not add details, contact information or attachments to an issue, comment, pull request or commit.

Ordinary usability problems that pose no privacy or safety risk can use the [synthetic issue form](https://github.com/ashwin5297/Wardnote-/issues/new?template=synthetic.yml).

## Maintainer procedure

- Enable **Private vulnerability reporting** in repository security settings and verify the form with a non-maintainer account. Confirm a named triage owner and backup before soliciting reports. Never move details into an issue thread. There is no guaranteed response time.
- Prioritize active disclosures, wrong-patient associations, corrupted clinical meaning and bypassed release controls. Acknowledge privately, assess affected versions and recipients, contain the affected path, and coordinate with privacy and clinical reviewers. Keep access restricted.
- Reproduce only with newly invented data. Add a regression test, review the fix and verify the packaged build. Publish affected versions, safe mitigations, upgrade or reimport steps and residual risks when disclosure is coordinated. Never include case details.
- Triage targets the latest release. Earlier versions have no promised backports. Upgrading does not repair previous exports. Review and quarantine affected copies under local policy.

[Threat model and intended use](docs/safety.md) · [Evaluation protocol](docs/evaluation.md)
