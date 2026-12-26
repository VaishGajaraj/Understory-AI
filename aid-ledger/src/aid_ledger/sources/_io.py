"""Shared helpers for reading raw files: CSVs that may sit inside zips, column lookup."""

from __future__ import annotations

import csv
import io
import sys
import zipfile
from collections.abc import Iterator
from pathlib import Path

csv.field_size_limit(min(sys.maxsize, 2**31 - 1))


def iter_csv_rows(path: Path, name_filter: str = "") -> Iterator[tuple[str, dict[str, str]]]:
    """Yield (member name, row) for a CSV file, or for every CSV inside a zip.

    `name_filter` keeps only zip members whose name contains it (case-insensitive).
    """
    if path.suffix.lower() == ".zip":
        with zipfile.ZipFile(path) as zf:
            for member in zf.namelist():
                low = member.lower()
                if not low.endswith(".csv") or name_filter.lower() not in low:
                    continue
                with zf.open(member) as raw:
                    text = io.TextIOWrapper(raw, encoding="utf-8-sig", newline="")
                    for row in csv.DictReader(text):
                        yield member, row
    elif path.suffix.lower() == ".csv":
        with path.open(newline="", encoding="utf-8-sig") as fh:
            for row in csv.DictReader(fh):
                yield path.name, row


def pick(row: dict[str, str], *candidates: str) -> str:
    """First non-empty value among candidate column names."""
    for c in candidates:
        v = row.get(c)
        if v is not None and v.strip():
            return v.strip()
    return ""


def has_any(row: dict[str, str], *candidates: str) -> bool:
    return any(c in row for c in candidates)


def files_in(directory: Path, *suffixes: str) -> list[Path]:
    if not directory.exists():
        return []
    return sorted(p for p in directory.rglob("*") if p.is_file() and p.suffix.lower() in suffixes)
