"""Core extraction and quality-control logic for DocExtract QC.

Design rule (non-negotiable): never guess a value. If a field cannot be
found in the PDF text, it stays empty and the row is flagged for review.
"""
from __future__ import annotations

import io
import re
from dataclasses import dataclass, field as dc_field
from datetime import datetime
from typing import Optional

import pymupdf  # PyMuPDF

# A PDF whose extracted text is shorter than this is treated as
# unreadable / scanned (image-only) and flagged instead of guessed at.
MIN_TEXT_CHARS = 20


@dataclass
class FieldSpec:
    """One field to extract from each PDF.

    Attributes:
        name: Column name shown in the output (e.g. "Policy Number").
        labels: Label aliases searched as ``Label: value`` in the text.
        pattern: Optional custom regex with one capture group. When given,
            it is tried before label matching.
        kind: "text" or "date". Date values are normalised to ISO
            ``YYYY-MM-DD`` when they parse; unparseable dates are kept
            raw and flagged.
    """

    name: str
    labels: list[str] = dc_field(default_factory=list)
    pattern: Optional[str] = None
    kind: str = "text"


DEFAULT_FIELDS: list[FieldSpec] = [
    FieldSpec(
        name="Title",
        labels=["Title", "Policy Title", "Document Title"],
    ),
    FieldSpec(
        name="Policy Number",
        labels=["Policy Number", "Policy No.", "Policy No", "Policy #", "Policy ID"],
        pattern=r"\bPOL[-\s]?\d{4}[-\s]?\d{3,}\b",
    ),
    FieldSpec(
        name="Effective Date",
        labels=[
            "Effective Date",
            "Policy Effective Date",
            "Effective From",
            "Start Date",
            "Date of Commencement",
        ],
        kind="date",
    ),
]

# Date formats we accept, tried in order. Ambiguous numeric dates are
# read day-first (DD/MM/YYYY), which matches Indian policy documents.
DATE_FORMATS = [
    "%Y-%m-%d",
    "%d/%m/%Y",
    "%d-%m-%Y",
    "%d.%m.%Y",
    "%d %b %Y",
    "%d %B %Y",
    "%b %d, %Y",
    "%B %d, %Y",
    "%d/%m/%y",
    "%d-%m-%y",
]

_DATE_CANDIDATE = re.compile(
    r"\b(?:\d{4}-\d{2}-\d{2}|\d{1,2}[/.\-]\d{1,2}[/.\-]\d{2,4}"
    r"|\d{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{4}"
    r"|(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{1,2},\s*\d{4})\b",
    re.IGNORECASE,
)


@dataclass
class ExtractedRow:
    """Extraction result for one PDF."""

    source_file: str
    values: dict[str, str]
    flags: list[str] = dc_field(default_factory=list)

    @property
    def is_clean(self) -> bool:
        return not self.flags

    def to_dict(self) -> dict:
        return {
            "source_file": self.source_file,
            "values": self.values,
            "flags": self.flags,
            "clean": self.is_clean,
        }


def extract_text(pdf_bytes: bytes) -> str:
    """Return all extractable text from a PDF, page by page."""
    parts: list[str] = []
    with pymupdf.open(stream=pdf_bytes, filetype="pdf") as doc:
        for page in doc:
            parts.append(page.get_text("text"))
    return "\n".join(parts)


def _clean(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip(" \t:;-")


def _match_label(text: str, labels: list[str]) -> Optional[str]:
    """Find ``Label: value`` (value = rest of that line)."""
    for label in labels:
        pattern = re.compile(
            r"(?im)^[ \t]*" + re.escape(label) + r"[ \t]*[:\-][ \t]*(.+?)[ \t]*$"
        )
        m = pattern.search(text)
        if m and _clean(m.group(1)):
            return _clean(m.group(1))
    return None


def _match_pattern(text: str, pattern: str) -> Optional[str]:
    try:
        rx = re.compile(pattern, re.IGNORECASE)
    except re.error:
        return None
    m = rx.search(text)
    if not m:
        return None
    value = m.group(1) if m.groups() else m.group(0)
    return _clean(value) or None


_LETTERHEAD_HINTS = ("ltd", "inc.", "company", "customer copy", "schedule", "regd")


def _first_heading_line(text: str) -> Optional[str]:
    """Fallback title: first plausible heading line.

    Only used for the Title field when no ``Title:`` label exists.
    Letterhead lines (company name, "Customer Copy", ...) are skipped,
    and a heading mentioning "policy" is preferred when present.
    """
    candidates: list[str] = []
    for line in text.splitlines():
        candidate = _clean(line)
        if not (3 <= len(candidate) <= 120):
            continue
        if ":" in candidate:
            continue
        letters = sum(c.isalpha() for c in candidate)
        if letters < max(3, len(candidate) // 3):
            continue
        if any(hint in candidate.lower() for hint in _LETTERHEAD_HINTS):
            continue
        candidates.append(candidate)
    for candidate in candidates:
        if "policy" in candidate.lower():
            return candidate
    return candidates[0] if candidates else None


def normalise_date(raw: str) -> Optional[str]:
    """Parse a date string to ISO ``YYYY-MM-DD``; None if unparseable."""
    candidate = _clean(raw)
    m = _DATE_CANDIDATE.search(candidate)
    if m:
        candidate = m.group(0)
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(candidate, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return None


def extract_row(
    source_file: str, pdf_bytes: bytes, fields: list[FieldSpec]
) -> ExtractedRow:
    """Extract all configured fields from one PDF and apply per-row QC."""
    values: dict[str, str] = {f.name: "" for f in fields}
    flags: list[str] = []

    try:
        text = extract_text(pdf_bytes)
    except Exception:
        return ExtractedRow(
            source_file=source_file,
            values=values,
            flags=["unreadable PDF (could not be opened)"],
        )

    if len(text.strip()) < MIN_TEXT_CHARS:
        return ExtractedRow(
            source_file=source_file,
            values=values,
            flags=["unreadable / no extractable text (possibly scanned)"],
        )

    for spec in fields:
        value: Optional[str] = None
        if spec.pattern:
            value = _match_pattern(text, spec.pattern)
        if value is None and spec.labels:
            value = _match_label(text, spec.labels)
        if value is None and spec.name.strip().lower() == "title":
            value = _first_heading_line(text)
        if value is None and spec.kind == "date":
            m = _DATE_CANDIDATE.search(text)
            if m:
                value = m.group(0)

        if value is None:
            flags.append(f"missing: {spec.name}")
            continue

        if spec.kind == "date":
            iso = normalise_date(value)
            if iso is None:
                values[spec.name] = value
                flags.append(f"unparseable date: {spec.name} = '{value}'")
            else:
                values[spec.name] = iso
        else:
            values[spec.name] = value

    return ExtractedRow(source_file=source_file, values=values, flags=flags)


def _unique_key_field(fields: list[FieldSpec]) -> Optional[str]:
    """Field used for duplicate detection (the policy-number-like field)."""
    for spec in fields:
        name = spec.name.strip().lower()
        if "policy" in name and ("number" in name or "no" in name or "id" in name):
            return spec.name
    return None


def apply_batch_qc(rows: list[ExtractedRow], fields: list[FieldSpec]) -> None:
    """Flag duplicate key values across the batch (in place)."""
    key_field = _unique_key_field(fields)
    if key_field is None:
        return
    seen: dict[str, list[ExtractedRow]] = {}
    for row in rows:
        value = row.values.get(key_field, "").strip().upper()
        if value:
            seen.setdefault(value, []).append(row)
    for value, group in seen.items():
        if len(group) > 1:
            others = ", ".join(r.source_file for r in group)
            for row in group:
                row.flags.append(
                    f"duplicate {key_field} '{row.values[key_field]}' "
                    f"(appears in: {others})"
                )


def parse_field_config(raw: Optional[list[dict]]) -> list[FieldSpec]:
    """Build FieldSpecs from a client-supplied JSON config.

    Each item: {"name": str, "pattern": optional regex,
    "labels": optional list, "kind": optional "text"|"date"}.
    Falls back to DEFAULT_FIELDS when raw is empty/None. A field named
    like a date field defaults to kind="date" unless told otherwise.
    """
    if not raw:
        return list(DEFAULT_FIELDS)
    specs: list[FieldSpec] = []
    for item in raw:
        name = str(item.get("name", "")).strip()
        if not name:
            continue
        labels = item.get("labels") or [name]
        kind = item.get("kind") or ("date" if "date" in name.lower() else "text")
        specs.append(
            FieldSpec(
                name=name,
                labels=[str(x) for x in labels],
                pattern=item.get("pattern") or None,
                kind=kind,
            )
        )
    return specs or list(DEFAULT_FIELDS)
