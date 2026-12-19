# Wardnote · Review clinical notes on your laptop

[Wardnote](../../README.md) · [English](en.md) · [中文（简体）](zh.md) · [हिन्दी](hi.md) · [Español](es.md) · [العربية](ar.md) · [Français](fr.md) · [বাংলা](bn.md) · [Português](pt.md) · [Bahasa Indonesia](id.md) · [اردو](ur.md)

Removing a name and chart number can leave enough clues to identify a patient. In this invented note the job and the bridge near a ferry are unusually specific. Use Wardnote to mask them while keeping the dose and the follow-up interval.

![Private source and proposed output with the ferry route highlighted for a final edit](../images/review-en.png)

## Start in hospital mode

[Download the ZIP](https://github.com/ashwin5297/Wardnote-/archive/refs/heads/main.zip) and extract it. Install Python 3.10 or later. Open a terminal in the folder containing `app.py`. Use the commands for your system.

**Windows PowerShell**

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe check_offline.py
.\.venv\Scripts\python.exe app.py ui --hospital-mode
```

**macOS / Linux**

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python check_offline.py
.venv/bin/python app.py ui --hospital-mode
```

Open [127.0.0.1:8765](http://127.0.0.1:8765). Choose **Final review language → English**. This changes review controls without translating clinical text. Scans need the local Tesseract `eng` pack. Check the original image for errors.

## Try a fictional record

Select **Import documents → Paste text**. Paste the example and select **Extract text**.

```text
Patient name: Fiction Sample
MRN: EX-EN-91
Address: Sampleton
Phone: 0000000000
Date of birth: 04/07/1931
Age: 94
Occupation: bell maker | Dose: metformin 500 mg
Route: the bridge by the west ferry
Plan: No vomiting. Review in 48 hours.
```

1. Mask age and occupation separately using **Resolve findings → Mask as private → Apply decisions**. Always inspect the surrounding text.
2. Choose **Compare & approve**. Select **the bridge by the west ferry** in the proposed output, then choose **Redact → Apply change**. The route becomes `<PRIVATE>`. The source stays intact.
3. Check that metformin 500 mg, no vomiting and the 48-hour review remain. Read the entire version again. Only an authorized reviewer should complete the four checks and select **Approve record**. Skip the record if uncertain.

Approved quotations for medication research can be exported as CSV or JSON. For MedGemma training, review the full conversation before using the JSONL.

## Protect patient information

Hospital mode disables external AI and built-in copying. Save downloads to encrypted storage outside cloud sync. Clearing the tab leaves downloaded files behind. Validate with invented examples from your hospital before use. Never post patient data on GitHub.

[README](../../README.md) · [User guide (English)](../user-guide.md) · [JSONL](../../examples/synthetic-languages.jsonl)
