"""The common record every source is loaded into: one row per award (or activity) per source."""

from __future__ import annotations

import csv
from dataclasses import asdict, dataclass, fields
from datetime import date
from pathlib import Path

SOURCES = ("usaspending", "fagov", "iati")


@dataclass
class Record:
    source: str  # one of SOURCES
    record_id: str  # unique within the source (award unique key, activity id, iati-identifier)
    award_id_raw: str  # the award number as the source writes it
    award_key: str  # normalised award number used for exact matching ("" if none)
    alt_keys: str  # other normalised ids for the same award, "|"-separated (parent PIID, URI)
    agency: str
    partner_raw: str
    partner: str  # canonical partner name after normalisation and aliases ("" if redacted)
    partner_uei: str
    redacted: bool  # the government withheld the partner; never matched, never re-identified
    title: str
    start: str  # ISO date or ""
    end: str
    fy_first: int  # first fiscal year with money on this award in this source
    fy_last: int
    obligated: float  # US dollars, current
    disbursed: float  # US dollars, current; 0.0 where the source has no disbursements
    n_transactions: int
    raw_file: str  # which raw file the record came from (path relative to the data dir)

    @property
    def alt_key_set(self) -> set[str]:
        return {k for k in self.alt_keys.split("|") if k}

    @property
    def all_keys(self) -> set[str]:
        keys = self.alt_key_set
        if self.award_key:
            keys.add(self.award_key)
        return keys


FIELDS = [f.name for f in fields(Record)]


def write_records(records: list[Record], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        w.writeheader()
        for r in sorted(records, key=lambda r: (r.source, r.record_id)):
            row = asdict(r)
            row["obligated"] = f"{r.obligated:.2f}"
            row["disbursed"] = f"{r.disbursed:.2f}"
            w.writerow(row)


def read_records(path: Path) -> list[Record]:
    out: list[Record] = []
    with path.open(newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            out.append(
                Record(
                    source=row["source"],
                    record_id=row["record_id"],
                    award_id_raw=row["award_id_raw"],
                    award_key=row["award_key"],
                    alt_keys=row["alt_keys"],
                    agency=row["agency"],
                    partner_raw=row["partner_raw"],
                    partner=row["partner"],
                    partner_uei=row["partner_uei"],
                    redacted=row["redacted"] == "True",
                    title=row["title"],
                    start=row["start"],
                    end=row["end"],
                    fy_first=int(row["fy_first"]),
                    fy_last=int(row["fy_last"]),
                    obligated=float(row["obligated"]),
                    disbursed=float(row["disbursed"]),
                    n_transactions=int(row["n_transactions"]),
                    raw_file=row["raw_file"],
                )
            )
    return out


def fiscal_year(d: date) -> int:
    """US government fiscal year: October to September, named for the year it ends."""
    return d.year + 1 if d.month >= 10 else d.year


def parse_date(text: str) -> date | None:
    text = (text or "").strip()[:10]
    if not text:
        return None
    try:
        return date.fromisoformat(text)
    except ValueError:
        pass
    for sep in ("/", "-"):
        parts = text.split(sep)
        if len(parts) == 3 and len(parts[2]) == 4:  # MM/DD/YYYY
            try:
                return date(int(parts[2]), int(parts[0]), int(parts[1]))
            except ValueError:
                return None
    return None


def parse_amount(text: str) -> float:
    text = (text or "").strip().replace(",", "").replace("$", "")
    if not text:
        return 0.0
    try:
        return float(text)
    except ValueError:
        return 0.0
