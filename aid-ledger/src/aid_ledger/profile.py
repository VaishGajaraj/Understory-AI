"""A short profile of each source's records: what came in before anything is matched."""

from __future__ import annotations

from collections import Counter
from pathlib import Path

from aid_ledger.ids import id_shape
from aid_ledger.records import SOURCES, Record


def profile(records: list[Record]) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for s in SOURCES:
        rs = [r for r in records if r.source == s]
        if not rs:
            continue
        years = [r.fy_first for r in rs if r.fy_first] + [r.fy_last for r in rs if r.fy_last]
        out[s] = {
            "records": len(rs),
            "obligated": sum(r.obligated for r in rs),
            "disbursed": sum(r.disbursed for r in rs),
            "partners": len({r.partner for r in rs if r.partner}),
            "redacted_records": sum(r.redacted for r in rs),
            "redacted_obligated": sum(r.obligated for r in rs if r.redacted),
            "with_award_key": sum(bool(r.award_key) for r in rs),
            "fy_range": (min(years), max(years)) if years else (0, 0),
            "id_shapes": Counter(id_shape(r.award_id_raw) for r in rs).most_common(6),
            "top_partners": Counter(
                {
                    p: sum(r.obligated for r in rs if r.partner == p)
                    for p in {r.partner for r in rs if r.partner}
                }
            ).most_common(10),
        }
    return out


def write_profile(prof: dict[str, dict], path: Path) -> None:
    def money(x: float) -> str:
        return f"${x / 1e6:,.1f}M"

    lines = ["# Source profile", ""]
    for s, p in prof.items():
        lines += [
            f"## {s}",
            "",
            f"- Records: {p['records']:,} (with a usable award number: {p['with_award_key']:,})",
            f"- Fiscal years: FY{p['fy_range'][0]} to FY{p['fy_range'][1]}",
            f"- Obligated: {money(p['obligated'])}; disbursed: {money(p['disbursed'])}",
            f"- Distinct partners: {p['partners']:,}",
            f"- Redacted partner: {p['redacted_records']:,} records, "
            f"{money(p['redacted_obligated'])}",
            "- Award number shapes: " + ", ".join(f"`{k}` x{v}" for k, v in p["id_shapes"]),
            "",
            "| Partner | Obligated |",
            "|---|---|",
            *(f"| {name} | {money(v)} |" for name, v in p["top_partners"]),
            "",
        ]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")
