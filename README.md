# DocExtract QC

**Bulk-extract structured fields from PDFs into a clean Excel sheet — with
quality-control flags instead of guesses.**

Built by [Siddhartha Kumar](https://github.com/sidgotam) · FastAPI · PyMuPDF · openpyxl

<!-- Screenshot: add a UI screenshot here, e.g. ![DocExtract QC UI](docs/screenshot.png) -->

## The problem

Businesses sit on thousands of near-identical PDFs — insurance policies,
invoices, certificates — and someone has to get the key fields (title,
policy number, effective date) into a spreadsheet. Doing it by hand is
slow and error-prone; naive scripts silently produce wrong or missing
values that nobody notices until much later.

DocExtract QC takes the opposite approach: extract what is actually in
the document, and **flag everything questionable for a human** — missing
fields, duplicate policy numbers, and scanned/unreadable files. A value
is never invented to fill a cell.

## Features

- **Batch upload** — drag & drop many PDFs at once
- **Configurable fields** — defaults are Title / Policy Number /
  Effective Date; add your own fields with optional regex patterns
- **Sample-first preview** — process the first 5 files and check the
  format before running the whole batch
- **QC flags, not guesses**
  - missing field → empty cell + `missing: <Field>` flag
  - duplicate policy number → every copy flagged, other files named
  - scanned / image-only PDF → flagged as unreadable
  - unparseable date → kept raw and flagged
- **Date normalisation** — `01/04/2026`, `1 May 2026`, `May 15, 2026`,
  `01.07.2026` all become ISO `2026-04-01` style dates
- **Two-sheet Excel output** — `Extracted` (all rows, flagged rows
  highlighted) and `Review` (only flagged rows, with reasons)
- **Full traceability** — every row carries its source filename
- **No build step, no API keys** — one HTML page + a small FastAPI app

## How it works

```
Browser (static/index.html)
   │  multipart upload: PDFs + field config
   ▼
FastAPI  ──►  app/extraction.py   PyMuPDF text extraction,
   │                              label/regex matching, QC rules
   │       ──►  app/excel.py       openpyxl workbook
   │                              (Extracted + Review sheets)
   ▼
JSON results + GET /api/download/{job_id} for the .xlsx
```

Extraction is deliberately simple and auditable: a field is matched by
an optional regex first, then by `Label: value` patterns (with label
aliases like `Policy No.`), then — for the title only — a heading-line
fallback that skips letterhead. Anything not found stays empty and is
flagged. See `AGENTS.md` for the QC rules in full.

## Run locally

```bash
git clone <your-repo-url>
cd docextract-qc
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000 — interactive API docs at `/docs`.

Try it with the bundled samples (12 policy PDFs, including deliberate
edge cases):

```bash
python samples/make_samples.py     # writes samples/pdfs/*.pdf
python tests/test_api.py           # end-to-end test, 41 checks
```

`samples/sample-output.xlsx` is the workbook produced from those 12
samples: 6 clean rows, 6 flagged (2 missing policy numbers, 1 duplicate
pair, 1 scanned file, 1 missing date).

## API

| Endpoint | Description |
|---|---|
| `GET /` | Single-page UI |
| `GET /api/health` | Liveness check |
| `POST /api/extract` | Multipart: `files` (PDFs), optional `fields` (JSON list of `{name, pattern?, labels?, kind?}`), optional `preview` (process only first N). Returns summary, rows with flags, and a download URL. |
| `GET /api/download/{job_id}` | Download the generated `.xlsx` |

Example field config:

```json
[
  {"name": "Title"},
  {"name": "Policy Number", "pattern": "POL-\\d{4}-\\d+"},
  {"name": "Effective Date"},
  {"name": "Premium", "pattern": "Premium:\\s*(Rs\\.\\s*[\\d,]+)"}
]
```

Fields with "date" in the name are treated as dates and normalised to
ISO format unless `kind` says otherwise. Duplicate detection runs on
the policy-number-like field.

## Deployment

The app is a single Uvicorn process with in-memory job state, so it
fits free tiers easily:

- **Render** — Web Service, build `pip install -r requirements.txt`,
  start `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- **Railway** — same start command; it detects Python automatically

Note: job state is in-memory and generated files live in a temp
directory, so downloads are short-lived and the app should run as a
single instance. For production scale, move jobs to a database +
object storage and process large batches in a background worker.

## Project layout

```
app/
  main.py         FastAPI app + endpoints
  extraction.py   field specs, matching, QC rules
  excel.py        workbook generation
static/
  index.html      single-page UI (no build step)
samples/
  make_samples.py sample PDF generator (edge cases included)
  sample-output.xlsx
tests/
  test_api.py     end-to-end checks
AGENTS.md         guidance for AI coding agents in this repo
EVIDENCE.md       Build with Codex evidence pack
```

## Roadmap

- OCR fallback for scanned PDFs (rows stay flagged as OCR-sourced)
- Background processing + progress for very large batches
- Per-field confidence indicators in the Review sheet
- CSV/JSON export alongside Excel
- Saved field templates per document type
