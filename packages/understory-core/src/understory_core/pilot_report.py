"""Pilot report: what Understory's 2020 radar results mean for EUDR plot screening.

The EU Deforestation Regulation (Regulation (EU) 2023/1115, amended by
Regulation (EU) 2025/2650) applies to large and medium operators from
30 December 2026 and to micro and small ones from 30 June 2027. An operator
must show that each plot a commodity came from was not deforested after
31 December 2020. That cut-off year is the one year the public Sentinel-1
coherence data set this repository uses covers (December 2019 to November
2020), so the radar results already in ``results/public-coherence`` speak
directly to the hardest plots: those cleared close to the cut-off, and those
the sky hid from optical satellites before it.

This module runs no new analysis and reads no remote data. It gathers the
per-site numbers a plot-screening team would ask about from five result
files that earlier studies wrote from real public data, tags each site with
its EU country risk class, and writes them to ``pilot-eudr.json`` and to a
marked table in ``docs/PILOT_EUDR.md``. ``--check`` fails if the table in
the report no longer matches the result files, so the report cannot drift
from the data.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

# Fewer cells than this and a share is not reported. Report presentation
# constants, not detection tunables: they change which committed numbers a
# buyer sees, never a result, and the --check sync test pins the output.
MIN_CELLS = 50

TABLE_START = "<!-- pilot-table:start -->"
TABLE_END = "<!-- pilot-table:end -->"

# Place name, country, and EU country risk class under Commission Implementing
# Regulation (EU) 2025/1093 (adopted 22 May 2025): the US, Canada and all EU
# member states are low risk; a country on neither list is standard risk.
SITE_INFO: dict[str, tuple[str, str, str]] = {
    "amazon-para": ("Pará", "Brazil", "standard"),
    "sumatra-riau": ("Riau, Sumatra", "Indonesia", "standard"),
    "central-kalimantan": ("Central Kalimantan", "Indonesia", "standard"),
    "congo-basin": ("Congo basin", "DR Congo", "standard"),
    "bolivia-chiquitania": ("Chiquitania", "Bolivia", "standard"),
    "honduras-moskitia": ("Mosquitia", "Honduras", "standard"),
    "guatemala-peten": ("Petén", "Guatemala", "standard"),
    "oregon-coast-range": ("Oregon Coast Range", "United States", "low"),
    "eastern-woodland": ("Virginia", "United States", "low"),
    "georgia-pine": ("Georgia pine", "United States", "low"),
    "alberta-boreal": ("Alberta", "Canada", "low"),
    "sweden-boreal": ("Boreal Sweden", "Sweden", "low"),
}

RESULT_FILES = (
    "confirm-watch",
    "hidden-alerts",
    "optical-wait",
    "later-clearing",
    "false-alarm-looks",
)

LEGAL_SOURCES = {
    "eudr": {
        "name": "Regulation (EU) 2023/1115 on deforestation-free products",
        "note": "cut-off date 31 December 2020; plot geolocation, a point under 4 ha "
        "and a polygon above",
        "url": "https://eur-lex.europa.eu/eli/reg/2023/1115/oj",
    },
    "eudr_amendment": {
        "name": "Regulation (EU) 2025/2650 amending Regulation (EU) 2023/1115",
        "note": "applies from 30 December 2026 (large and medium operators) and "
        "30 June 2027 (micro and small)",
        "url": "https://eur-lex.europa.eu/eli/reg/2025/2650/oj",
    },
    "country_risk": {
        "name": "Commission Implementing Regulation (EU) 2025/1093",
        "note": "country risk classes: low, standard, high",
        "url": "https://eur-lex.europa.eu/eli/reg_impl/2025/1093/oj",
    },
}


def _site(result: dict[str, Any], name: str) -> dict[str, Any]:
    for row in result["sites"]:
        if row["site"] == name:
            return row
    raise KeyError(f"{name} missing from a result file")


REPORT_RATE = 0.01  # the later-clearing rate the 2021 columns report


def _wait_share(group: dict[str, Any] | None) -> float | None:
    """An optical-wait share, or None when its group has too few alerts to report."""
    if not group or group.get("alerts", 0) < MIN_CELLS:
        return None
    return group.get("share with no clear look by 31 December")


def _at_rate(rates: list[dict[str, Any]], rate: float) -> dict[str, Any]:
    for row in rates:
        if row["false alarm rate"] == rate:
            return row
    raise KeyError(f"later-clearing has no result at a {rate:.1%} false-alarm rate")


def site_evidence(name: str, results: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Collect one site's screening numbers from the loaded result files.

    A site a study could not read (a ``status`` row) gives no numbers from
    that study, and a share drawn from fewer than ``MIN_CELLS`` cells or
    alerts is left out rather than shown.
    """
    place, country, risk = SITE_INFO[name]
    rows = {study: _site(results[study], name) for study in RESULT_FILES}
    ok = {study: row for study, row in rows.items() if "status" not in row}
    watch = ok.get("confirm-watch", {}).get("all alerts", {})
    alerts = ok.get("hidden-alerts", {}).get("all alerts", {})
    wait = ok.get("optical-wait", {})
    looks = ok.get("false-alarm-looks", {})
    later = _at_rate(ok["later-clearing"]["rates"], REPORT_RATE) if "later-clearing" in ok else {}
    cut_2021 = later.get("first alert season", {}).get("forest cut 2021", {"cells": 0})
    fall_share = cut_2021.get("fall") if cut_2021["cells"] >= MIN_CELLS else None
    by_season = wait.get("alerts on 2020 clearing, by season", {})
    return {
        "site": name,
        "place": place,
        "country": country,
        "EU risk class": risk,
        "2020 clearing found": watch.get("2020 clearings found"),
        "stable forest flagged": watch.get("false alarms on stable forest"),
        "alerts that are 2020 clearing": alerts.get("share on 2020 clearing"),
        "found clearing with no clear image by 31 December 2020": _wait_share(
            wait.get("alerts on 2020 clearing")
        ),
        "found fall clearing with no clear image by 31 December 2020": _wait_share(
            by_season.get("fall")
        ),
        "false alarms that read open in 2020 images": looks.get(
            "false alarms reading open in 2020"
        ),
        "forest loss dated 2021 flagged in 2020": later.get("cut 2021, flagged in 2020"),
        "forest loss dated 2021 flagged in 2020: cells": cut_2021["cells"],
        "forest loss dated 2021 flagged in 2020: first flagged September-November": fall_share,
    }


def load_results(directory: Path) -> dict[str, dict[str, Any]]:
    return {name: json.loads((directory / f"{name}.json").read_text()) for name in RESULT_FILES}


def evidence(directory: Path) -> dict[str, Any]:
    """Build the pilot's evidence from the result files in ``directory``."""
    results = load_results(directory)
    order = [s["site"] for s in json.loads((directory / "summary.json").read_text())["sites"]]
    rank = {"standard": 0, "low": 1}
    order.sort(key=lambda name: rank[SITE_INFO[name][2]])
    sources: dict[str, Any] = {}
    for result in results.values():
        sources.update(result["sources"])
    return {
        "buyer": "EU operators and traders screening plots under the EUDR",
        "watch": results["confirm-watch"]["watch"],
        "2021 columns": f"two-signal watch at a {REPORT_RATE * 100:g} % rate, set on stable forest "
        "(sections 4.17 and 4.48)",
        "sites": [site_evidence(name, results) for name in order],
        "result files": [f"{name}.json" for name in RESULT_FILES],
        "sources": {**sources, **LEGAL_SOURCES},
    }


def _pct(value: float | None) -> str:
    if value is None:
        return "–"
    if value == 0:
        return "0 %"
    if 0 < value < 0.001:
        return "<0.1 %"
    if round(value * 100, 1) < 10:
        return f"{value * 100:.1f} %"
    # Mirror the low end: a share just short of all must not print as 100 %.
    if 0.995 <= value < 1:
        return ">99 %"
    return f"{value * 100:.0f} %"


def render_table(rows: list[dict[str, Any]]) -> str:
    """The report's evidence table, one line per site."""
    head = (
        "| Site | EU risk class | 2020 clearing the watch finds | Forest it flags wrongly "
        "| Alerts that are real clearing | Found clearing with no clear image by 31 Dec 2020 "
        "| The same, fall alerts | 2021-dated loss flagged in 2020 (first flagged Sep–Nov) |\n"
        "|---|---|---|---|---|---|---|---|"
    )
    lines = [head]
    for r in rows:
        fall = r["forest loss dated 2021 flagged in 2020: first flagged September-November"]
        where = r["place"] if r["country"] in r["place"] else f"{r['place']}, {r['country']}"
        lines.append(
            f"| {where} | {r['EU risk class']} "
            f"| {_pct(r['2020 clearing found'])} "
            f"| {_pct(r['stable forest flagged'])} "
            f"| {_pct(r['alerts that are 2020 clearing'])} "
            f"| {_pct(r['found clearing with no clear image by 31 December 2020'])} "
            f"| {_pct(r['found fall clearing with no clear image by 31 December 2020'])} "
            f"| {_pct(r['forest loss dated 2021 flagged in 2020'])} ({_pct(fall)}) |"
        )
    return "\n".join(lines)


def replace_table(doc: str, table: str) -> str:
    """Put ``table`` between the report's markers."""
    start, end = doc.index(TABLE_START), doc.index(TABLE_END)
    return doc[: start + len(TABLE_START)] + "\n" + table + "\n" + doc[end:]


def main(argv: list[str] | None = None) -> int:
    """Write the EUDR pilot evidence from the real result files, or check the report."""
    import argparse

    parser = argparse.ArgumentParser(prog="understory-pilot-report", description=main.__doc__)
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    parser.add_argument("--doc", type=Path, default=Path("docs/PILOT_EUDR.md"))
    parser.add_argument(
        "--check", action="store_true", help="fail if the report's table is out of date"
    )
    args = parser.parse_args(argv)
    data = evidence(args.dir)
    table = render_table(data["sites"])
    doc = args.doc.read_text()
    updated = replace_table(doc, table)
    if args.check:
        if updated != doc:
            print(f"{args.doc} is out of date; run understory-pilot-report")
            return 1
        print(f"{args.doc} matches the result files")
        return 0
    (args.dir / "pilot-eudr.json").write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    args.doc.write_text(updated)
    print(table)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
