"""Why does the 2020 watch miss large clearings at Petén and Riau?

``docs/CLEARING_PATCHES.md`` found that at Petén and Riau a cell inside a
large 2020 clearing is flagged no more often than a lone cleared cell,
while at nine other tiles it is flagged 2.6-6.9 times as often. The watch
compares each 2020 growing season (March-May, June-August,
September-November) with the winter before it (December 2019 to February
2020). A clearing made during that winter is already in the baseline, so
the watch has no drop left to see.

This module tests that with the Sentinel-2 scene class. For each watched
cell of a large patch (20+ cells) it finds the first 2020 month in which
the cell looks mostly bare (not-vegetated looks at least as often as
vegetated ones) and stays so: at least half of its later months with a
look are also mostly bare. A patch's month is the median over its watched
cells, rounded to the nearer month. A patch whose watched cells mostly had
no clear look at all in January-February is set apart as "no clear winter
look", because a winter clearing there could not have been seen. The
result gives, for found and missed patches separately, the share first
seen bare in January-February (inside the radar baseline), in each growing
season, in December, never, or with no clear winter look.

Per site and per group only: no coordinates, no patch list.

Prediction, committed before the run:

(a) At Petén and at Riau, missed large patches are first seen bare in
    January-February at least 1.5 times as often as found large patches.
(b) The share of all large patches first seen bare in January-February is
    higher at Petén than at each of the nine tiles where the watch finds
    75 % or more of large patches.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from understory_core.public_coherence import Site

PERIODS = {
    "January-February": (0, 1),
    "March-May": (2, 4),
    "June-August": (5, 7),
    "September-November": (8, 10),
    "December": (11, 11),
}
MIN_BARE_SHARE = 0.25  # a patch with fewer of its cells ever bare counts as never seen bare
MIN_GROUP = 10
WINTER = (0, 1)  # January and February: the 2020 part of the radar baseline
TROPICAL = (
    "amazon-para",
    "sumatra-riau",
    "central-kalimantan",
    "congo-basin",
    "bolivia-chiquitania",
    "honduras-moskitia",
    "guatemala-peten",
)


def first_bare_month(vegetated: np.ndarray, bare: np.ndarray) -> np.ndarray:
    """Per cell, the first month (0-11) that looks mostly bare and stays so; -1 if none.

    A month is mostly bare when it has a look and not-vegetated looks are at
    least as many as vegetated ones. It counts only if at least half of the
    cell's later months with a look are mostly bare too, so one stray
    not-vegetated look (haze, a cloud edge) cannot date a clearing.
    """
    looked = (vegetated.astype(np.int16) + bare) > 0
    mostly_bare = looked & (bare >= vegetated)
    # counts over months strictly after m: reverse cumulative sums, shifted by one
    later_looks = np.flip(np.cumsum(np.flip(looked, 0), 0), 0) - looked
    later_bare = np.flip(np.cumsum(np.flip(mostly_bare, 0), 0), 0) - mostly_bare
    stays = mostly_bare & ((later_looks == 0) | (2 * later_bare >= later_looks))
    any_month = stays.any(axis=0)
    first = np.argmax(stays, axis=0).astype(np.int8)
    return np.where(any_month, first, -1).astype(np.int8)


def winter_look(vegetated: np.ndarray, bare: np.ndarray) -> np.ndarray:
    """Cells with at least one clear land look in January or February 2020."""
    months = list(WINTER)
    return (vegetated[months].sum(axis=0) + bare[months].sum(axis=0)) > 0


NO_WINTER_LOOK = -2


def patch_first_bare(
    labels: np.ndarray,
    n: int,
    first: np.ndarray,
    watched: np.ndarray,
    winter: np.ndarray | None = None,
) -> np.ndarray:
    """Per patch, the median first-bare month over its watched cells, rounded to the nearer month.

    -1 if under a quarter of those cells ever look bare; ``NO_WINTER_LOOK``
    if ``winter`` is given and most of them had no clear look in
    January-February, so a winter clearing could not have been seen.
    """
    use = watched & (labels > 0)
    flat_labels = labels[use]
    order = np.argsort(flat_labels, kind="stable")
    sorted_labels = flat_labels[order]
    sorted_first = first[use][order]
    sorted_winter = (winter[use] if winter is not None else np.ones(use.sum(), bool))[order]
    bounds = np.searchsorted(sorted_labels, np.arange(1, n + 2))
    out = np.full(n, -1, dtype=np.int8)
    for i in range(n):
        months = sorted_first[bounds[i] : bounds[i + 1]]
        if not months.size:
            continue
        if sorted_winter[bounds[i] : bounds[i + 1]].mean() < 0.5:
            out[i] = NO_WINTER_LOOK
            continue
        seen = months[months >= 0]
        if seen.size >= MIN_BARE_SHARE * months.size:
            out[i] = int(np.floor(np.median(seen) + 0.5))
    return out


def period_shares(months: np.ndarray) -> dict[str, Any]:
    """Share of patches first seen bare in each period, and never."""
    n = int(months.size)
    out: dict[str, Any] = {"patches": n}
    if n < MIN_GROUP:
        return out
    for name, (lo, hi) in PERIODS.items():
        out[name] = round(float(((months >= lo) & (months <= hi)).mean()), 4)
    out["never seen bare"] = round(float((months == -1).mean()), 4)
    out["no clear winter look"] = round(float((months == NO_WINTER_LOOK).mean()), 4)
    return out


def site_clearing_timing(site: Site) -> dict[str, Any]:
    """First-bare timing of found and missed large patches at one site."""
    from understory_core.clearing_patches import LARGE, earlier_loss_outside, patch_table, patches
    from understory_core.confirm_watch import first_flag_season
    from understory_core.later_clearing import distance_to_loss
    from understory_core.s2_cloud import site_scene
    from understory_core.two_signal_sequential import site_signals

    data = site_signals(site)
    if "status" in data:
        return data
    forest = data["forest"]
    flag = np.where(forest, first_flag_season(data["signals"], forest), -1)
    labels, n = patches(data["cleared-any"])
    distance = distance_to_loss(earlier_loss_outside(data["prior"], labels))
    table = patch_table(labels, n, flag, data["cleared"], distance)
    scene = site_scene(site)
    veg, bare = scene["vegetated"], scene["bare"]
    bare_month = patch_first_bare(
        labels, n, first_bare_month(veg, bare), data["cleared"], winter_look(veg, bare)
    )
    large = (table["size"] >= LARGE) & (table["watched"] > 0)
    found = large & (table["season"] >= 0)
    missed = large & (table["season"] < 0)
    return {
        "site": site.name,
        "large patches": period_shares(bare_month[large]),
        "found": period_shares(bare_month[found]),
        "missed": period_shares(bare_month[missed]),
    }


def check_prediction(rows: list[dict[str, Any]], strong: list[str]) -> dict[str, Any]:
    """Score the committed predictions; ``strong`` are the tiles finding 75 %+ of large patches."""
    by = {r["site"]: r for r in rows if "status" not in r}
    a = []
    for name in ("guatemala-peten", "sumatra-riau"):
        r = by.get(name)
        found = r["found"].get("January-February") if r else None
        missed = r["missed"].get("January-February") if r else None
        if found is None or missed is None:
            a.append({"site": name, "held": None, "note": "too few patches to test"})
        elif found == 0 and missed == 0:
            a.append({"site": name, "held": None, "note": "no winter-bare patches in either group"})
        else:
            held = missed >= 1.5 * found if found > 0 else missed > 0
            a.append({"site": name, "held": held, "missed": missed, "found": found})
    peten = by.get("guatemala-peten", {}).get("large patches", {}).get("January-February")
    b = []
    for name in strong:
        other = by.get(name, {}).get("large patches", {}).get("January-February")
        if peten is None or other is None:
            b.append({"site": name, "held": None, "note": "too few patches to test"})
        else:
            b.append({"site": name, "held": peten > other, "tropical": name in TROPICAL})
    return {
        "(a)": a,
        "(b)": b,
        "(b) note (added after review)": "January-February bare looks at the temperate and "
        "boreal tiles can be leaf-off or low winter light, so only the tropical rows of (b) "
        "can be read",
    }


TABLE_START = "<!-- timing-table:start -->"
TABLE_END = "<!-- timing-table:end -->"


def render_table(rows: list[dict[str, Any]]) -> str:
    """Found against missed large patches, by when they first look bare."""
    from understory_core.clearing_patches import PLACES
    from understory_core.pilot_report import _pct

    lines = [
        "| Site | Large patches found / missed | Jan-Feb: found / missed "
        "| Sep-Nov: found / missed | Never stays bare: found / missed "
        "| No clear winter look: found / missed |",
        "|---|---|---|---|---|---|",
    ]
    ok = {r["site"]: r for r in rows if "status" not in r}
    for name in [n for n in PLACES if n in ok]:
        f, m = ok[name]["found"], ok[name]["missed"]

        def pair(key: str, f: dict[str, Any] = f, m: dict[str, Any] = m) -> str:
            return f"{_pct(f.get(key))} / {_pct(m.get(key))}"

        lines.append(
            f"| {PLACES[name]} | {f['patches']} / {m['patches']} | {pair('January-February')} "
            f"| {pair('September-November')} | {pair('never seen bare')} "
            f"| {pair('no clear winter look')} |"
        )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    """When do found and missed large 2020 clearings first look bare in Sentinel-2?"""
    import argparse
    import json
    from pathlib import Path

    from understory_core.public_coherence import SITES, SOURCES
    from understory_core.s2_cloud import SOURCE

    parser = argparse.ArgumentParser(prog="understory-clearing-timing", description=main.__doc__)
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    parser.add_argument("--doc", type=Path, default=Path("docs/CLEARING_PATCHES.md"))
    parser.add_argument(
        "--table-only", action="store_true", help="rewrite the doc table from the last run"
    )
    args = parser.parse_args(argv)
    if args.table_only:
        rows = json.loads((args.dir / "clearing-timing.json").read_text())["sites"]
        write_table(args.doc, rows)
        return 0
    order = [s["site"] for s in json.loads((args.dir / "summary.json").read_text())["sites"]]
    patch_rows = json.loads((args.dir / "clearing-patches.json").read_text())["sites"]
    from understory_core.clearing_patches import LARGE, size_name

    big = size_name(LARGE, None)
    strong = [
        r["site"]
        for r in patch_rows
        if "status" not in r
        and r["by size"][big].get("patches the watch covers", 0) >= MIN_GROUP
        and r["by size"][big].get("share found", 0) >= 0.75
    ]
    rows = []
    for name in order:
        result = site_clearing_timing(SITES[name])
        rows.append(result)
        print(f"{name:20s} {json.dumps(result)}", flush=True)
    out = args.dir / "clearing-timing.json"
    out.write_text(
        json.dumps(
            {
                "large patch": "20+ eight-way connected 2020 clearing cells with watched "
                "forest (clearing-patches.json)",
                "first bare": "first 2020 month whose Sentinel-2 looks are mostly not vegetated "
                "(SCL 5 at least as often as SCL 4) and that stays so (at least half of later "
                "months with a look also mostly bare); median over the patch's watched cells, "
                f"rounded; never if under {MIN_BARE_SHARE:.0%} of them ever look bare; "
                "no clear winter look if most of them had no clear look in January-February",
                "radar baseline": "December 2019 to February 2020",
                "sites": rows,
                "prediction": check_prediction(rows, strong),
                "sources": {**SOURCES, "scene": SOURCE},
            },
            indent=2,
        )
        + "\n"
    )
    print(f"wrote {out}")
    if args.doc.exists() and TABLE_START in args.doc.read_text():
        write_table(args.doc, rows)
    return 0


def write_table(doc_path: Any, rows: list[dict[str, Any]]) -> None:
    """Put the timing table between its markers in the doc."""
    doc = doc_path.read_text()
    start, end = doc.index(TABLE_START) + len(TABLE_START), doc.index(TABLE_END)
    doc_path.write_text(doc[:start] + "\n" + render_table(rows) + "\n" + doc[end:])
    print(f"wrote {doc_path}")
