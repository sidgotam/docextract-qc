# AGENTS.md — working in this repo

Guidance for AI coding agents (Codex or otherwise) contributing to
DocExtract QC.

## What this project is

A FastAPI web app that bulk-extracts structured fields (default: Title,
Policy Number, Effective Date) from text-based PDFs into an Excel
workbook, with quality-control flags instead of guesses.

## Stack

- Python 3.12, FastAPI + Uvicorn
- PyMuPDF (`import pymupdf`) for PDF text extraction
- openpyxl for the .xlsx output
- Vanilla HTML/CSS/JS frontend in `static/index.html` (no build step,
  no CDN dependencies — keep it that way)
- reportlab only for generating sample PDFs; httpx only for tests

## Commands

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload        # run the app on :8000
python samples/make_samples.py       # regenerate the 12 sample PDFs
python tests/test_api.py             # end-to-end test (41 checks)
```

## Layout

- `app/main.py` — FastAPI app, endpoints, in-memory job registry
- `app/extraction.py` — field specs, regex/label matching, QC rules
- `app/excel.py` — workbook writing (Extracted + Review sheets)
- `static/index.html` — single-page UI
- `samples/make_samples.py` — sample PDF generator with edge cases
- `tests/test_api.py` — end-to-end checks via FastAPI TestClient

## Non-negotiable rules

1. **Never guess a value.** If a field is not found in the PDF text, it
   stays empty and the row is flagged (`missing: <Field>`). Do not add
   fuzzy inference, defaults, or "best effort" fills.
2. **Unreadable means flagged, not OCR'd silently.** A PDF with almost
   no extractable text is flagged as possibly scanned. If OCR is ever
   added, it must be explicit and its rows must stay flagged as
   OCR-sourced.
3. **Every row keeps its source filename.** Traceability back to the
   original PDF is the whole point of the QC design.
4. **Duplicates are flagged on every copy**, with the other filenames
   named in the reason.
5. **Dates normalise to ISO `YYYY-MM-DD`** when they parse; an
   unparseable date is kept raw and flagged, never dropped or invented.
   Ambiguous numeric dates are read day-first (DD/MM/YYYY).

## Conventions

- Typed code with docstrings; keep `extraction.py` free of web-framework
  imports so the core logic stays unit-testable.
- New extraction behaviour needs a sample PDF case in
  `samples/make_samples.py` and a check in `tests/test_api.py`.
- Run `python tests/test_api.py` before committing; all checks must pass.
- No paid services or API keys. The app must run fully offline after
  `pip install`.
- Do not invent benchmark numbers, user counts, or accuracy claims in
  docs or UI copy.
