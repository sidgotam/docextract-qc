"""Excel workbook generation for DocExtract QC (openpyxl).

Two sheets:
- "Extracted": every processed PDF, one row each.
- "Review": only flagged rows, with the reason(s) they need a human look.
"""
from __future__ import annotations

from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from .extraction import ExtractedRow, FieldSpec

_HEADER_FILL = PatternFill("solid", fgColor="1F4E79")
_HEADER_FONT = Font(bold=True, color="FFFFFF")
_FLAG_FILL = PatternFill("solid", fgColor="FCE4E4")
_WRAP = Alignment(wrap_text=True, vertical="top")


def _style_header(ws, ncols: int) -> None:
    for col in range(1, ncols + 1):
        cell = ws.cell(row=1, column=col)
        cell.fill = _HEADER_FILL
        cell.font = _HEADER_FONT
        cell.alignment = Alignment(vertical="center")
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(ncols)}1"


def _autosize(ws, widths: list[int]) -> None:
    for i, width in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = width


def write_workbook(
    rows: list[ExtractedRow], fields: list[FieldSpec], out_path: Path
) -> Path:
    """Write the Extracted + Review workbook and return its path."""
    wb = Workbook()
    field_names = [f.name for f in fields]

    ws = wb.active
    ws.title = "Extracted"
    headers = field_names + ["Source File", "QC Flags"]
    ws.append(headers)
    for row in rows:
        ws.append(
            [row.values.get(name, "") for name in field_names]
            + [row.source_file, "; ".join(row.flags)]
        )
        if row.flags:
            for col in range(1, len(headers) + 1):
                ws.cell(row=ws.max_row, column=col).fill = _FLAG_FILL
                ws.cell(row=ws.max_row, column=col).alignment = _WRAP
    _style_header(ws, len(headers))
    _autosize(ws, [34] * len(field_names) + [30, 52])

    review = wb.create_sheet("Review")
    review_headers = ["Source File", "Reason(s)"] + field_names
    review.append(review_headers)
    for row in rows:
        if row.flags:
            review.append(
                [row.source_file, "; ".join(row.flags)]
                + [row.values.get(name, "") for name in field_names]
            )
            for col in range(1, len(review_headers) + 1):
                review.cell(row=review.max_row, column=col).alignment = _WRAP
    _style_header(review, len(review_headers))
    _autosize(review, [30, 64] + [34] * len(field_names))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out_path)
    return out_path
