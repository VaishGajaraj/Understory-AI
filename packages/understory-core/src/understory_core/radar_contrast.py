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
stable forest (no Hansen loss in 2001-2023) for each signal (0.5 means no
different from stable forest, 1 means above all of it), and, for stable
forest itself, the median and spread of the raw signal: coherence (0-1)
and VH drop (dB). It also gives, per large patch, the mean rank of its
watched cells in its best season, so found and missed patches can be
compared patch by patch. These ranks are against stable forest in each
season, not the exact ranks the section 4.19 cleaned watch used.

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
MIN_PATCHES = 10
PREDICTED_CEILING = 0.75  # prediction (c): Petén's best-season rank stays below this


def mean_rank(reference: np.ndarray, values: np.ndarray) -> float | None:
    """Mean rank (0-1, ties at the middle) of ``values`` among ``reference``."""
    from understory_core.two_signal_held_out import _rank

    if values.size < MIN_CELLS or reference.size == 0:
        return None
    return round(float(_rank(reference, values).mean()), 4)


def spread(values: np.ndarray) -> dict[str, float]:
    """Median and interquartile range of finite values; None for both if there are none."""
    finite = values[np.isfinite(values)]
    if finite.size == 0:
        return {"median": None, "iqr": None}  # type: ignore[dict-item]
    q1, med, q3 = np.percentile(finite, [25, 50, 75])
    return {"median": round(float(med), 4), "iqr": round(float(q3 - q1), 4)}


def site_radar_contrast(site: Site) -> dict[str, Any]:
    """Radar contrast of large and lone 2020 clearings against forest at one site."""
    from understory_core.clearing_patches import LARGE, patches
    from understory_core.confirm_watch import first_flag_season
    from understory_core.two_signal_held_out import _rank
    from understory_core.two_signal_sequential import site_signals

    data = site_signals(site)
    if "status" in data:
        return data
    forest, stable, watched = data["forest"], data["stable"], data["cleared"]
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
    flag = np.where(forest, first_flag_season(data["signals"], forest), -1)
    in_large = labels * large
    found = np.zeros(n + 1, bool)
    found[np.unique(in_large[large & (flag >= 0)])] = True
    patch_cells = np.bincount(in_large.ravel(), minlength=n + 1).astype(float)
    best_patch = {name: np.zeros(n + 1) for name in SIGNALS}
    for season in SEASONS:
        row: dict[str, Any] = {}
        for name in SIGNALS:
            layer = data["signals"][name][season]
            ref = layer[stable]
            row[name] = {
                "large clearings, mean rank": mean_rank(ref, layer[large]),
                "lone cells, mean rank": mean_rank(ref, layer[lone]),
                "stable forest": spread(ref),
            }
            ranks = np.zeros(layer.shape)
            ranks[large] = _rank(ref, layer[large])
            sums = np.bincount(in_large.ravel(), weights=ranks.ravel(), minlength=n + 1)
            with np.errstate(invalid="ignore", divide="ignore"):
                best_patch[name] = np.fmax(best_patch[name], sums / patch_cells)
        out["seasons"][season] = row
    out["seasons with large below lone"] = sum(
        1
        for s in SEASONS
        for name in SIGNALS
        if None
        not in (
            out["seasons"][s][name]["large clearings, mean rank"],
            out["seasons"][s][name]["lone cells, mean rank"],
        )
        and out["seasons"][s][name]["large clearings, mean rank"]
        < out["seasons"][s][name]["lone cells, mean rank"]
    )
    has = patch_cells > 0
    has[0] = False
    out["large patches, median best-season rank"] = {
        name: {
            "found": _median(best_patch[name][has & found]),
            "missed": _median(best_patch[name][has & ~found]),
            "found patches": int((has & found).sum()),
            "missed patches": int((has & ~found).sum()),
        }
        for name in SIGNALS
    }
    return out


def _median(values: np.ndarray) -> float | None:
    return round(float(np.median(values)), 4) if values.size >= MIN_PATCHES else None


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
    p_drop = peten["seasons"]["spring"]["vh-drop"]["stable forest"]["median"]
    m_drop = mosq["seasons"]["spring"]["vh-drop"]["stable forest"]["median"]
    c = []
    for signal in SIGNALS:
        p = best(peten, signal)
        held = None if p is None else p < PREDICTED_CEILING
        c.append({"signal": signal, "held": held, "Petén": p})
    return {
        "(a)": a,
        "(b)": {
            "held": None if p_drop is None or m_drop is None else p_drop > m_drop,
            "Petén": p_drop,
            "Mosquitia": m_drop,
            "note": "scored on stable forest after review (the committed wording said forest)",
        },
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
        "| Seasons x signals with large below lone | Large patches, coherence rank: "
        "found / missed | Stable forest spring VH drop, dB (IQR) |",
        "|---|---|---|---|---|---|",
    ]
    ok = {r["site"]: r for r in rows if "status" not in r}
    for name in [n for n in PLACES if n in ok]:
        r = ok[name]
        drop = r["seasons"]["spring"]["vh-drop"]["stable forest"]
        lone = "lone cells, mean rank"
        per_patch = r["large patches, median best-season rank"]["coherence"]
        lines.append(
            f"| {PLACES[name]} "
            f"| {num(best(r, 'coherence'))} / {num(best(r, 'coherence', lone))} "
            f"| {num(best(r, 'vh-drop'))} / {num(best(r, 'vh-drop', lone))} "
            f"| {r['seasons with large below lone']} of 6 "
            f"| {num(per_patch['found'])} / {num(per_patch['missed'])} "
            f"| {num(drop['median'])} ({num(drop['iqr'])}) |"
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
                "rank": "mean rank among the site's stable forest cells (no Hansen loss "
                "2001-2023) in each season, 0-1, ties at the middle; 0.5 is no different from "
                "stable forest; not the exact ranks of the section 4.19 cleaned watch",
                "best-season rank per patch": "mean rank of a large patch's watched cells, "
                "highest over the three seasons; found means any watched cell flagged by the "
                "section 4.19 cleaned watch",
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
