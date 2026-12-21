"""DocExtract QC — FastAPI application.

Run locally:
    uvicorn app.main:app --reload

Endpoints:
    GET  /                        single-page UI
    GET  /api/health              liveness check
    POST /api/extract             batch-extract PDFs (multipart)
    GET  /api/download/{job_id}   download the generated .xlsx
"""
from __future__ import annotations

import base64
import json
import tempfile
import uuid
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

from .excel import write_workbook
from .extraction import (
    apply_batch_qc,
    extract_row,
    parse_field_config,
)

BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"
JOBS_DIR = Path(tempfile.gettempdir()) / "docextract-qc-jobs"
JOBS_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI(
    title="DocExtract QC",
    description=(
        "Bulk-extract structured fields from text-based PDFs into Excel, "
        "with QC flags instead of guesses."
    ),
    version="1.0.0",
)

# Simple in-memory job registry: job_id -> {"xlsx": Path, "summary": dict}.
# Fine for a single-instance demo/portfolio deployment; swap for a real
# store (DB + object storage) if this ever runs multi-instance.
JOBS: dict[str, dict] = {}


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "service": "docextract-qc"}


@app.post("/api/extract")
async def extract(
    files: list[UploadFile] = File(...),
    fields: Optional[str] = Form(
        None,
        description=(
            'Optional JSON list of field configs, e.g. '
            '[{"name": "Title"}, {"name": "Policy Number", '
            '"pattern": "POL-\\\\d+"}, {"name": "Effective Date"}]. '
            "Defaults to Title / Policy Number / Effective Date."
        ),
    ),
    preview: Optional[int] = Form(
        None, description="Process only the first N files (sample-first)."
    ),
    preview_q: Optional[int] = Query(None, alias="preview"),
) -> dict:
    """Extract fields from a batch of PDFs and build the Excel file."""
    pdf_files = [f for f in files if (f.filename or "").lower().endswith(".pdf")]
    if not pdf_files:
        raise HTTPException(status_code=400, detail="No PDF files were uploaded.")

    field_config = None
    if fields:
        try:
            field_config = json.loads(fields)
        except json.JSONDecodeError:
            raise HTTPException(
                status_code=400, detail="`fields` must be valid JSON."
            )
    specs = parse_field_config(field_config)

    limit = preview if preview is not None else preview_q
    selected = pdf_files[:limit] if limit and limit > 0 else pdf_files

    rows = []
    for upload in selected:
        data = await upload.read()
        rows.append(extract_row(upload.filename or "unnamed.pdf", data, specs))
    apply_batch_qc(rows, specs)

    job_id = uuid.uuid4().hex[:12]
    xlsx_path = JOBS_DIR / f"docextract-{job_id}.xlsx"
    write_workbook(rows, specs, xlsx_path)

    flagged = sum(1 for r in rows if r.flags)
    summary = {
        "total": len(rows),
        "clean": len(rows) - flagged,
        "flagged": flagged,
        "preview": bool(limit and limit > 0),
        "uploaded": len(pdf_files),
    }
    JOBS[job_id] = {"xlsx": xlsx_path, "summary": summary}

    return {
        "job_id": job_id,
        "summary": summary,
        "fields": [s.name for s in specs],
        "rows": [r.to_dict() for r in rows],
        "download_url": f"/api/download/{job_id}",
        # Inline copy so the download also works on serverless hosts
        # where the follow-up request may hit a different instance.
        "xlsx_base64": base64.b64encode(xlsx_path.read_bytes()).decode(),
        "xlsx_filename": "docextract-qc-results.xlsx",
    }


@app.get("/api/download/{job_id}")
def download(job_id: str) -> FileResponse:
    job = JOBS.get(job_id)
    if job is None or not Path(job["xlsx"]).exists():
        raise HTTPException(status_code=404, detail="Job not found or expired.")
    return FileResponse(
        job["xlsx"],
        media_type=(
            "application/vnd.openxmlformats-officedocument"
            ".spreadsheetml.sheet"
        ),
        filename="docextract-qc-results.xlsx",
    )


@app.get("/", response_class=HTMLResponse)
def index() -> HTMLResponse:
    return HTMLResponse((STATIC_DIR / "index.html").read_text(encoding="utf-8"))


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
