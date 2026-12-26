"""Build the reconciled ledger from matched links, plus the partner table and the
reconciliation summary (THE NUMBER's second half: share of dollars that reconcile)."""

from __future__ import annotations

import csv
import hashlib
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

from aid_ledger.match import Pair
from aid_ledger.records import SOURCES, Record


class _UnionFind:
    def __init__(self) -> None:
        self.parent: dict[str, str] = {}

    def find(self, x: str) -> str:
        self.parent.setdefault(x, x)
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: str, b: str) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[max(ra, rb)] = min(ra, rb)


def _uid(r: Record) -> str:
    return f"{r.source}:{r.record_id}"


@dataclass
class LedgerRow:
    ledger_id: str
    members: list[Record]
    tolerance: float

    def by_source(self, source: str) -> list[Record]:
        return [m for m in self.members if m.source == source]

    @property
    def sources(self) -> list[str]:
        return [s for s in SOURCES if self.by_source(s)]

    def obligated(self, source: str) -> float:
        return round(sum(m.obligated for m in self.by_source(source)), 2)

    def disbursed(self, source: str) -> float:
        return round(sum(m.disbursed for m in self.by_source(source)), 2)

    @property
    def redacted(self) -> bool:
        return any(m.redacted for m in self.members)

    @property
    def agreement(self) -> str:
        if len(self.sources) < 2:
            return "single source"
        amounts = [self.obligated(s) for s in self.sources if self.obligated(s) > 0]
        if len(amounts) < 2:
            return "no comparable amounts"
        lo, hi = min(amounts), max(amounts)
        return "agree" if lo / hi >= 1 - self.tolerance else "disagree"

    def as_row(self) -> dict[str, str]:
        keys = Counter(m.award_key for m in self.members if m.award_key)
        partner = next(
            (m.partner_raw for s in SOURCES for m in self.by_source(s) if m.partner_raw), ""
        )
        row = {
            "ledger_id": self.ledger_id,
            "award_key": keys.most_common(1)[0][0] if keys else "",
            "partner": "REDACTED (withheld by source)" if self.redacted else partner,
            "partner_canonical": next((m.partner for m in self.members if m.partner), ""),
            "partner_uei": next((m.partner_uei for m in self.members if m.partner_uei), ""),
            "sources": "+".join(self.sources),
            "n_sources": str(len(self.sources)),
            "agreement": self.agreement,
            "fy_first": str(
                min(m.fy_first for m in self.members if m.fy_first)
                if any(m.fy_first for m in self.members)
                else ""
            ),
            "fy_last": str(max(m.fy_last for m in self.members)),
        }
        for s in SOURCES:
            row[f"obligated_{s}"] = f"{self.obligated(s):.2f}" if self.by_source(s) else ""
        for s in ("fagov", "iati"):
            row[f"disbursed_{s}"] = f"{self.disbursed(s):.2f}" if self.by_source(s) else ""
        row["members"] = "|".join(sorted(_uid(m) for m in self.members))
        return row


LEDGER_FIELDS = [
    "ledger_id", "award_key", "partner", "partner_canonical", "partner_uei", "sources",
    "n_sources", "agreement", "fy_first", "fy_last", "obligated_usaspending", "obligated_fagov",
    "obligated_iati", "disbursed_fagov", "disbursed_iati", "members",
]  # fmt: skip


def build_ledger(records: list[Record], links: list[Pair], tolerance: float) -> list[LedgerRow]:
    uf = _UnionFind()
    for r in records:
        uf.find(_uid(r))
    for p in links:
        uf.union(_uid(p.left), _uid(p.right))
    groups: dict[str, list[Record]] = defaultdict(list)
    for r in records:
        groups[uf.find(_uid(r))].append(r)
    rows = []
    for members in groups.values():
        ids = "|".join(sorted(_uid(m) for m in members))
        lid = "L" + hashlib.sha1(ids.encode()).hexdigest()[:10]
        rows.append(LedgerRow(lid, members, tolerance))
    return sorted(rows, key=lambda r: (-max(r.obligated(s) for s in SOURCES), r.ledger_id))


def write_ledger(rows: list[LedgerRow], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=LEDGER_FIELDS)
        w.writeheader()
        for r in rows:
            w.writerow(r.as_row())


def write_partners(records: list[Record], path: Path) -> None:
    """One row per canonical partner: the raw spellings each source uses, UEIs, dollars."""
    agg: dict[str, dict] = defaultdict(
        lambda: {"variants": set(), "ueis": set(), **{s: 0.0 for s in SOURCES}}
    )
    for r in records:
        if r.redacted or not r.partner:
            continue
        a = agg[r.partner]
        a["variants"].add(f"{r.source}: {r.partner_raw}")
        if r.partner_uei:
            a["ueis"].add(r.partner_uei)
        a[r.source] += r.obligated
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["partner_canonical", *(f"obligated_{s}" for s in SOURCES), "ueis", "spellings"])
        for name, a in sorted(agg.items(), key=lambda kv: -max(kv[1][s] for s in SOURCES)):
            w.writerow(
                [name, *(f"{a[s]:.2f}" for s in SOURCES), "|".join(sorted(a["ueis"])),
                 " || ".join(sorted(a["variants"]))]
            )  # fmt: skip


def reconciliation(rows: list[LedgerRow], records: list[Record]) -> dict:
    """Dollar shares by how many sources an award appears in, per source and per window.

    "Common window" is the fiscal years every source covers (ForeignAssistance.gov
    stops at FY2024), so a USAspending FY2026 award is not counted as missing from it.
    """
    present = {s for s in SOURCES if any(r.source == s for r in records)}
    last = {s: max((r.fy_last for r in records if r.source == s), default=0) for s in present}
    first = {
        s: min((r.fy_first for r in records if r.source == s and r.fy_first), default=0)
        for s in present
    }
    window = (max(first.values(), default=0), min(last.values(), default=0))
    out: dict = {"window": window, "sources": sorted(present), "by_source": {}}
    for s in sorted(present):
        stats = {"all": Counter(), "common": Counter()}
        for row in rows:
            for m in row.by_source(s):
                in_window = window[0] <= m.fy_first <= window[1] if m.fy_first else False
                bucket = (
                    "redacted" if m.redacted
                    else f"{len(row.sources)}_sources" if len(row.sources) > 1
                    else "only_here"
                )  # fmt: skip
                for scope, on in (("all", True), ("common", in_window)):
                    if on:
                        stats[scope][bucket] += m.obligated
                        stats[scope]["total"] += m.obligated
                        stats[scope]["records"] += 1
                        if row.agreement == "agree":
                            stats[scope]["reconciled"] += m.obligated
        out["by_source"][s] = stats
    disagree = [r for r in rows if r.agreement == "disagree"]
    out["disagreements"] = sorted(
        disagree,
        key=lambda r: (
            -(max(r.obligated(s) for s in r.sources) - min(r.obligated(s) for s in r.sources))
        ),
    )[:15]
    out["n_awards"] = len(rows)
    out["n_multi"] = sum(1 for r in rows if len(r.sources) > 1)
    return out


def write_reconciliation(rec: dict, path: Path) -> None:
    def money(x: float) -> str:
        return f"${x / 1e6:,.1f}M"

    lines = [
        "# Reconciliation summary",
        "",
        f"Sources loaded: {', '.join(rec['sources'])}. Awards in the ledger: {rec['n_awards']:,}, "
        f"of which {rec['n_multi']:,} appear in more than one source.",
        "Common window (fiscal years every loaded source covers): "
        f"FY{rec['window'][0]} to FY{rec['window'][1]}.",
        "",
        "Shares are of each source's own obligated dollars. Reconciled means the award was",
        "found in another source and the obligated amounts agree within the tolerance in",
        "config. A low share is a finding about the records, not an accusation about the money.",
        "",
    ]
    for scope, title in (("common", "Common window"), ("all", "All years")):
        lines += [
            f"## {title}",
            "",
            "| Source | Records | Obligated | Reconciled | In 3 sources | In 2 sources "
            "| Only here | Redacted |",
            "|---|---|---|---|---|---|---|---|",
        ]
        for s, stats in rec["by_source"].items():
            st = stats[scope]
            tot = st["total"] or 1.0
            lines.append(
                f"| {s} | {st['records']:,} | {money(st['total'])} | "
                + " | ".join(
                    f"{st[b] / tot:.0%}"
                    for b in ("reconciled", "3_sources", "2_sources", "only_here", "redacted")
                )
                + " |"
            )
        lines.append("")
    if rec["disagreements"]:
        lines += [
            "## Largest dollar disagreements between sources",
            "",
            "| Award | Partner | Sources | Obligated by source |",
            "|---|---|---|---|",
        ]
        for r in rec["disagreements"]:
            row = r.as_row()
            amounts = ", ".join(f"{s} {money(r.obligated(s))}" for s in r.sources)
            award = row["award_key"] or row["ledger_id"]
            lines.append(f"| {award} | {row['partner']} | {row['sources']} | {amounts} |")
        lines.append("")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")
