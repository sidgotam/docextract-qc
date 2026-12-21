"""End-to-end test for DocExtract QC (no pytest needed).

Generates the 12 sample PDFs, uploads them through the real API with
FastAPI's TestClient, and verifies extraction, QC flags, preview mode,
custom fields, and the downloaded workbook's sheets. Also saves the
full-batch workbook to samples/sample-output.xlsx.

Run from the project root:
    python tests/test_api.py
"""
from __future__ import annotations

import io
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from fastapi.testclient import TestClient  # noqa: E402
from openpyxl import load_workbook  # noqa: E402

from app.main import app  # noqa: E402

PDF_DIR = ROOT / "samples" / "pdfs"
client = TestClient(app)
passed = 0


def check(label: str, condition: bool, detail: str = "") -> None:
    global passed
    status = "PASS" if condition else "FAIL"
    print(f"[{status}] {label}" + (f" — {detail}" if detail else ""))
    if not condition:
        raise SystemExit(f"Test failed: {label} {detail}")
    passed += 1


def upload(paths: list[Path], **form):
    files = [
        ("files", (p.name, p.read_bytes(), "application/pdf")) for p in paths
    ]
    return client.post("/api/extract", files=files, data=form)


def main() -> None:
    # 0. Generate samples.
    subprocess.run(
        [sys.executable, str(ROOT / "samples" / "make_samples.py")],
        check=True, capture_output=True,
    )
    pdfs = sorted(PDF_DIR.glob("*.pdf"))
    check("12 sample PDFs generated", len(pdfs) == 12, f"got {len(pdfs)}")

    # 1. Health + UI.
    check("GET /api/health", client.get("/api/health").json()["status"] == "ok")
    check("GET / serves UI", "DocExtract QC" in client.get("/").text)

    # 2. Full batch with default fields.
    res = upload(pdfs)
    check("POST /api/extract 200", res.status_code == 200, res.text[:200])
    data = res.json()
    s = data["summary"]
    check("summary total=12", s["total"] == 12, str(s))
    check("summary clean=6", s["clean"] == 6, str(s))
    check("summary flagged=6", s["flagged"] == 6, str(s))

    rows = {r["source_file"]: r for r in data["rows"]}

    r1 = rows["policy-01.pdf"]
    check("policy-01 title", r1["values"]["Title"] == "Health Shield Plus Insurance Policy")
    check("policy-01 number", r1["values"]["Policy Number"] == "POL-2026-1001")
    check("policy-01 date normalised", r1["values"]["Effective Date"] == "2026-04-01",
          r1["values"]["Effective Date"])
    check("policy-01 flagged duplicate", any("duplicate" in f for f in r1["flags"]),
          str(r1["flags"]))

    check("ISO date kept", rows["policy-02.pdf"]["values"]["Effective Date"] == "2026-04-15")
    check("'1 May 2026' parsed", rows["policy-03.pdf"]["values"]["Effective Date"] == "2026-05-01")
    check("'May 15, 2026' parsed", rows["policy-04.pdf"]["values"]["Effective Date"] == "2026-05-15")
    check("'01-06-2026' parsed day-first", rows["policy-05.pdf"]["values"]["Effective Date"] == "2026-06-01")
    check("'01.07.2026' parsed", rows["policy-06.pdf"]["values"]["Effective Date"] == "2026-07-01")

    r7 = rows["policy-07.pdf"]
    check("heading-style title found", r7["values"]["Title"] == "Student Care Education Policy",
          r7["values"]["Title"])
    check("'Policy No.' label variant", r7["values"]["Policy Number"] == "POL-2026-1007")
    check("policy-07 clean", r7["clean"], str(r7["flags"]))

    for name in ("policy-08-missing-number.pdf", "policy-09-missing-number.pdf"):
        r = rows[name]
        check(f"{name} number empty (not guessed)", r["values"]["Policy Number"] == "")
        check(f"{name} flagged missing",
              any("missing: Policy Number" in f for f in r["flags"]), str(r["flags"]))

    r10 = rows["policy-10-duplicate.pdf"]
    check("duplicate flagged", any("duplicate" in f for f in r10["flags"]), str(r10["flags"]))

    r11 = rows["policy-11-scanned.pdf"]
    check("scanned flagged unreadable",
          any("unreadable" in f for f in r11["flags"]), str(r11["flags"]))
    check("scanned values all empty", all(v == "" for v in r11["values"].values()))

    r12 = rows["policy-12-missing-date.pdf"]
    check("missing date flagged",
          any("missing: Effective Date" in f for f in r12["flags"]), str(r12["flags"]))
    check("missing date empty (not guessed)", r12["values"]["Effective Date"] == "")

    # 3. Download workbook and verify sheets.
    dl = client.get(data["download_url"])
    check("GET download 200", dl.status_code == 200)
    check("download is xlsx", "spreadsheetml" in dl.headers["content-type"])
    out = ROOT / "samples" / "sample-output.xlsx"
    out.write_bytes(dl.content)
    wb = load_workbook(io.BytesIO(dl.content))
    check("workbook sheets", wb.sheetnames == ["Extracted", "Review"], str(wb.sheetnames))
    ws = wb["Extracted"]
    headers = [c.value for c in ws[1]]
    check("Extracted headers",
          headers == ["Title", "Policy Number", "Effective Date", "Source File", "QC Flags"],
          str(headers))
    check("Extracted has 12 data rows", ws.max_row == 13, f"max_row={ws.max_row}")
    review = wb["Review"]
    check("Review has 6 flagged rows", review.max_row == 7, f"max_row={review.max_row}")
    review_files = {review.cell(row=i, column=1).value for i in range(2, 8)}
    check("Review lists the right files", review_files == {
        "policy-01.pdf", "policy-08-missing-number.pdf",
        "policy-09-missing-number.pdf", "policy-10-duplicate.pdf",
        "policy-11-scanned.pdf", "policy-12-missing-date.pdf",
    }, str(review_files))

    # 4. Preview mode: first 5 only.
    res = upload(pdfs, preview="5")
    data = res.json()
    check("preview processes 5", data["summary"]["total"] == 5, str(data["summary"]))
    check("preview knows 12 uploaded", data["summary"]["uploaded"] == 12)

    # 5. Custom fields with regex.
    custom = json.dumps([
        {"name": "Policy Number", "pattern": r"POL-\d{4}-\d+"},
        {"name": "Premium", "pattern": r"Premium:\s*(Rs\.\s*[\d,]+)"},
    ])
    res = upload(pdfs[:3], fields=custom)
    data = res.json()
    check("custom fields applied", data["fields"] == ["Policy Number", "Premium"])
    check("custom regex extracted premium",
          data["rows"][0]["values"]["Premium"] == "Rs. 12,499",
          str(data["rows"][0]["values"]))

    # 6. Error paths.
    res = client.post("/api/extract",
                      files=[("files", ("notes.txt", b"hello", "text/plain"))])
    check("non-PDF upload rejected 400", res.status_code == 400)
    check("unknown job 404", client.get("/api/download/nope123").status_code == 404)

    print(f"\nAll {passed} checks passed.")
    print(f"Sample workbook saved to {out}")


if __name__ == "__main__":
    main()
