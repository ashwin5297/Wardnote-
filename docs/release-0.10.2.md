# Wardnote 0.10.2 · PDF safety and local imports

**Reimport the originals into a new batch.** Wardnote rejects older review formats. Treat any existing blackout PDFs as unreviewed even if someone approved the associated text. Check earlier shares and interrupted imports under your hospital’s privacy and retention procedures. Older browser imports could leave a `wardnote-…/document.*` copy in system temporary storage or in the configured private folder. This update does not remove existing files or recall downloads.

## What changed

- **PDFs stay private.** Every blackout preview has a warning on each page and lives in `unreviewed-pdfs/`. The audit keeps the preview unreviewed. A location removed during final text review may still be visible on the preview. Never distribute it. [PDF handling](user-guide.md#permanent-pdf-blackout)
- **Browser uploads stay in memory.** The local service reads PDF and structured data directly from uploaded bytes. It sends scans to local Tesseract through a pipe. Browser caches, third-party software and operating system storage still need protection. [Storage controls](user-guide.md#protect-local-copies)
- **Marathi names get an additional check.** Wardnote now recognizes the short name field `नाव`. Try the [Hindi, Marathi and mixed-script scans](user-guide.md#try-the-ocr-examples) and check the clinical details against each source.

## Before using patient records

Test fictional replicas of your own forms, languages and scan quality. Have authorized reviewers check each proposed export against the original for identifiers, rare combinations of details and changes in clinical meaning. Automated detection can miss identifying details.

[Install Wardnote](../README.md#quick-start) · [Illustrated guides](../README.md#illustrated-guides) · [Previous version](release-0.10.1.md)
