"""How far does a 2020 clearing stand out from forest in the radar, season by season?

The watch ranks each cell's 12-day coherence and its VH backscatter drop
(from the December-February baseline) against the site's own forest, and
flags the cells ranked highest. A clearing is found only if it ranks above
almost all forest in at least one season. ``docs/CLEARING_PATCHES.md``
found that at Petén a cell inside a large 2020 clearing is flagged no more
often than a lone cleared cell, while at Mosquitia, the other Central
American tile, it is flagged nearly four times as often, and that winter
timing does not explain the gap.

This module asks whether the radar signal itself separates the two. For
each site and season it gives, for the watched cells of large clearings
(20+ cells) and of lone cleared cells, their mean rank among the site's
forest for each signal (0.5 means no different from forest, 1 means above
all of it), and, for the forest itself, the median and spread of the raw
signal: coherence (0-1) and VH drop (dB). If the forest itself changes a
lot in a season, clearings have less room to stand out.

Per site and per group only: no coordinates, no patch list.

Prediction, committed before the run:

(a) In its best season, the mean rank of Petén's large-clearing cells is
    lower than Mosquitia's for both coherence and VH drop.
(b) Petén's forest has a larger median VH drop in spring (March-May)
    than Mosquitia's forest.
(c) At Petén, the best-season mean rank of large-clearing cells is below
    0.75 for both signals.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from understory_core.public_coherence import Site

SIGNALS = ("coherence", "vh-drop")
SEASONS = ("spring", "summer", "fall")
MIN_CELLS = 50


def mean_rank(reference: np.ndarray, values: np.ndarray) -> float | None:
    """Mean rank (0-1, ties at the middle) of ``values`` among ``reference``."""
    from understory_core.two_signal_held_out import _rank

    if values.size < MIN_CELLS or reference.size == 0:
        return None
    return round(float(_rank(reference, values).mean()), 4)


def spread(values: np.ndarray) -> dict[str, float]:
    """Median and interquartile range of finite values."""
    finite = values[np.isfinite(values)]
    q1, med, q3 = np.percentile(finite, [25, 50, 75])
    return {"median": round(float(med), 4), "iqr": round(float(q3 - q1), 4)}


def site_radar_contrast(site: Site) -> dict[str, Any]:
    """Radar contrast of large and lone 2020 clearings against forest at one site."""
    from understory_core.clearing_patches import LARGE, patches
    from understory_core.two_signal_sequential import site_signals

    data = site_signals(site)
    if "status" in data:
        return data
    forest, watched = data["forest"], data["cleared"]
    labels, n = patches(data["cleared-any"])
    size = np.bincount(labels.ravel(), minlength=n + 1)
    size[0] = 0
    cell_size = size[labels]
    large = watched & (cell_size >= LARGE)
    lone = watched & (cell_size == 1)
    out: dict[str, Any] = {
        "site": site.name,
        "large-clearing cells": int(large.sum()),
        "lone cleared cells": int(lone.sum()),
        "seasons": {},
    }
    for season in SEASONS:
        row: dict[str, Any] = {}
        for name in SIGNALS:
            layer = data["signals"][name][season]
            ref = layer[forest]
            row[name] = {
                "large clearings, mean rank": mean_rank(ref, layer[large]),
                "lone cells, mean rank": mean_rank(ref, layer[lone]),
                "forest": spread(ref),
            }
        out["seasons"][season] = row
    return out


def best(row: dict[str, Any], signal: str, key: str = "large clearings, mean rank") -> float | None:
    """The highest mean rank over the seasons for one signal."""
    values = [row["seasons"][s][signal][key] for s in SEASONS]
    values = [v for v in values if v is not None]
    return max(values) if values else None


def check_prediction(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Score the committed predictions."""
    by = {r["site"]: r for r in rows if "status" not in r}
    peten, mosq = by.get("guatemala-peten"), by.get("honduras-moskitia")
    if not peten or not mosq:
        return {"note": "a Central American site could not be read"}
    a = []
    for signal in SIGNALS:
        p, m = best(peten, signal), best(mosq, signal)
        a.append(
            {
                "signal": signal,
                "held": None if p is None or m is None else p < m,
                "Petén": p,
                "Mosquitia": m,
            }
        )
    p_drop = peten["seasons"]["spring"]["vh-drop"]["forest"]["median"]
    m_drop = mosq["seasons"]["spring"]["vh-drop"]["forest"]["median"]
    c = []
    for signal in SIGNALS:
        p = best(peten, signal)
        c.append({"signal": signal, "held": None if p is None else p < 0.75, "Petén": p})
    return {
        "(a)": a,
        "(b)": {"held": p_drop > m_drop, "Petén": p_drop, "Mosquitia": m_drop},
        "(c)": c,
    }


TABLE_START = "<!-- contrast-table:start -->"
TABLE_END = "<!-- contrast-table:end -->"


def render_table(rows: list[dict[str, Any]]) -> str:
    """Best-season mean rank of large and lone clearings, and the forest's spring change."""
    from understory_core.clearing_patches import PLACES

    def num(value: float | None, digits: int = 2) -> str:
        return "–" if value is None else f"{value:.{digits}f}"

    lines = [
        "| Site | Coherence rank, large / lone | VH-drop rank, large / lone "
        "| Forest spring VH drop, dB (IQR) | Forest spring coherence (IQR) |",
        "|---|---|---|---|---|",
    ]
    ok = {r["site"]: r for r in rows if "status" not in r}
    for name in [n for n in PLACES if n in ok]:
        r = ok[name]
        spring = r["seasons"]["spring"]
        drop, coh = spring["vh-drop"]["forest"], spring["coherence"]["forest"]
        lone = "lone cells, mean rank"
        lines.append(
            f"| {PLACES[name]} "
            f"| {num(best(r, 'coherence'))} / {num(best(r, 'coherence', lone))} "
            f"| {num(best(r, 'vh-drop'))} / {num(best(r, 'vh-drop', lone))} "
            f"| {num(drop['median'])} ({num(drop['iqr'])}) "
            f"| {num(coh['median'])} ({num(coh['iqr'])}) |"
        )
    return "\n".join(lines)


def write_table(doc_path: Any, rows: list[dict[str, Any]]) -> None:
    """Put the contrast table between its markers in the doc."""
    doc = doc_path.read_text()
    start, end = doc.index(TABLE_START) + len(TABLE_START), doc.index(TABLE_END)
    doc_path.write_text(doc[:start] + "\n" + render_table(rows) + "\n" + doc[end:])
    print(f"wrote {doc_path}")


def main(argv: list[str] | None = None) -> int:
    """How far large and lone 2020 clearings stand out from forest in each radar signal."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.public_coherence import SITES, SOURCES

    parser = argparse.ArgumentParser(prog="understory-radar-contrast", description=main.__doc__)
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    parser.add_argument("--doc", type=Path, default=Path("docs/CLEARING_PATCHES.md"))
    parser.add_argument(
        "--table-only", action="store_true", help="rewrite the doc table from the last run"
    )
    args = parser.parse_args(argv)
    out = args.dir / "radar-contrast.json"
    if args.table_only:
        write_table(args.doc, json.loads(out.read_text())["sites"])
        return 0
    order = [s["site"] for s in json.loads((args.dir / "summary.json").read_text())["sites"]]
    rows = []
    for name in order:
        result = site_radar_contrast(SITES[name])
        rows.append(result)
        print(f"{name:20s} {json.dumps(result)[:160]}", flush=True)
    out.write_text(
        json.dumps(
            {
                "rank": "mean rank among the site's watched forest cells, 0-1, ties at the "
                "middle; 0.5 is no different from forest (section 4.19 ranks)",
                "large clearings": "watched cells of 2020 clearings of 20+ cells "
                "(clearing-patches.json)",
                "lone cells": "watched cells of single-cell 2020 clearings",
                "units": "coherence 0-1; VH drop in dB from the December-February baseline",
                "sites": rows,
                "prediction": check_prediction(rows),
                "sources": SOURCES,
            },
            indent=2,
        )
        + "\n"
    )
    print(f"wrote {out}")
    if args.doc.exists() and TABLE_START in args.doc.read_text():
        write_table(args.doc, rows)
    return 0
