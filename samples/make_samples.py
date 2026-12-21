"""Generate 12 sample policy PDFs for demo + testing.

Edge cases baked in:
- 7 clean policies with varied date formats / label styles
- 2 with a missing policy number            -> flagged "missing"
- 1 duplicating policy #1's number          -> both flagged "duplicate"
- 1 image-only (no text layer, like a scan) -> flagged "unreadable"
- 1 with a missing effective date           -> flagged "missing"

Usage:
    python samples/make_samples.py [output_dir]
"""
from __future__ import annotations

import sys
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

OUT_DIR = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent / "pdfs"

# (filename, title or None for heading-style, policy number or None,
#  effective date string or None, label style)
SAMPLES = [
    ("policy-01.pdf", "Health Shield Plus Insurance Policy", "POL-2026-1001", "01/04/2026", "std"),
    ("policy-02.pdf", "Motor Protect Comprehensive Policy", "POL-2026-1002", "2026-04-15", "std"),
    ("policy-03.pdf", "Home Guard Property Insurance", "POL-2026-1003", "1 May 2026", "std"),
    ("policy-04.pdf", "Travel Safe International Policy", "POL-2026-1004", "May 15, 2026", "std"),
    ("policy-05.pdf", "Life Secure Term Insurance Policy", "POL-2026-1005", "01-06-2026", "std"),
    ("policy-06.pdf", "Business Shield Liability Policy", "POL-2026-1006", "01.07.2026", "std"),
    ("policy-07.pdf", "Student Care Education Policy", "POL-2026-1007", "15/07/2026", "heading"),
    ("policy-08-missing-number.pdf", "Senior Citizen Health Policy", None, "01/08/2026", "std"),
    ("policy-09-missing-number.pdf", "Two Wheeler Insurance Policy", None, "2026-08-10", "std"),
    ("policy-10-duplicate.pdf", "Health Shield Plus Insurance Policy (Renewal Copy)", "POL-2026-1001", "01/04/2027", "std"),
    # policy-11 is the image-only scan, generated separately below.
    ("policy-12-missing-date.pdf", "Crop Protect Agriculture Policy", "POL-2026-1012", None, "std"),
]


def make_policy_pdf(path: Path, title, number, date, style) -> None:
    c = canvas.Canvas(str(path), pagesize=A4)
    _, height = A4
    y = height - 90
    c.setFont("Helvetica-Bold", 16)
    c.drawString(60, y, "SecureLife Insurance Company Ltd.")
    y -= 28
    c.setFont("Helvetica", 11)
    c.drawString(60, y, "Policy Schedule — Customer Copy")
    y -= 44

    c.setFont("Helvetica", 12)
    if style == "heading":
        # No "Title:" label — title only as a heading line, and the
        # "Policy No." label variant.
        c.setFont("Helvetica-Bold", 14)
        c.drawString(60, y, title)
        y -= 32
        c.setFont("Helvetica", 12)
        if number:
            c.drawString(60, y, f"Policy No.: {number}")
            y -= 24
    else:
        c.drawString(60, y, f"Title: {title}")
        y -= 24
        if number:
            c.drawString(60, y, f"Policy Number: {number}")
            y -= 24
    if date:
        c.drawString(60, y, f"Effective Date: {date}")
        y -= 24
    c.drawString(60, y, "Premium: Rs. 12,499 per annum")
    y -= 24
    c.drawString(60, y, "Sum Insured: Rs. 5,00,000")
    y -= 44
    c.setFont("Helvetica", 10)
    c.drawString(60, y, "This is a computer-generated sample document for testing.")
    c.showPage()
    c.save()


def make_scanned_pdf(path: Path) -> None:
    """Image-only PDF: shapes but no text layer, like a scanned page."""
    c = canvas.Canvas(str(path), pagesize=A4)
    width, height = A4
    c.setFillColorRGB(0.92, 0.92, 0.90)
    c.rect(40, 40, width - 80, height - 80, stroke=0, fill=1)
    c.setFillColorRGB(0.55, 0.55, 0.55)
    y = height - 120
    for _ in range(18):  # grey bars simulating scanned text lines
        c.rect(70, y, width - 140, 7, stroke=0, fill=1)
        y -= 26
    c.showPage()
    c.save()


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for filename, title, number, date, style in SAMPLES:
        make_policy_pdf(OUT_DIR / filename, title, number, date, style)
        print(f"wrote {filename}")
    make_scanned_pdf(OUT_DIR / "policy-11-scanned.pdf")
    print("wrote policy-11-scanned.pdf")
    print(f"\n12 sample PDFs in {OUT_DIR}")


if __name__ == "__main__":
    main()
