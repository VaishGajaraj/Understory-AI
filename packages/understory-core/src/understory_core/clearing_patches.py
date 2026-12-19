"""Which kinds of clearing does the 2020 radar watch see: size, remoteness and timing.

Studies of illicit forest loss in Central America do not look at single
pixels. Sesnie et al. (2017) grouped Hansen loss into patches and found
that the patches they tied to cocaine trafficking differed from the
background in size, in when the loss happened and in how fast it went;
they estimated that trafficking accounts for 15-30 % of yearly national
forest loss in Honduras, Guatemala and Nicaragua, 30-60 % of it inside
protected areas. Those features come from yearly optical loss maps. A
radar watch could add two things a yearly map cannot: a date within the
year, and a look through cloud. Before anyone builds on that, a methods
question has to be answered: which patches does the watch actually see?

This module answers it with public data only. At each of the twelve study
tiles it takes the cells Hansen marks as cleared in 2020 (``site_signals``),
groups touching cells (eight-way) into patches on the ~90 m grid, and asks,
for patches of each size and each distance from earlier (2001-2019) loss,
what share the cleaned 2020 watch flagged in at least one cell (section
4.19, 1 % yearly false-alarm budget, ``confirm_watch.first_flag_season``).
For the largest patches it also gives the season the watch first saw them.

Everything is reported per site and per band, never per patch: the output
holds no coordinates and says nothing about who cleared any place. Patch
features are not evidence that a clearing was illicit; they are the
measurements that published studies use, and this checks whether radar
can supply them.

Prediction, committed before the run:

(a) At every site with at least 10 patches of 20 or more cells, the share
    of those large patches the watch finds is at least twice the share of
    single-cell patches it finds.
(b) At Petén and Mosquitia, large patches (20+ cells) more than 10 cells
    from earlier loss are found at least as often as large patches within
    2 cells of it, where both groups hold at least 5 patches.
(c) At Petén and Mosquitia, more of the found large patches are first
    flagged in summer than in spring or fall (section 4.8 found the
    Central American clearings visible mainly in June-August).
"""

from __future__ import annotations

from typing import Any, cast

import numpy as np

from understory_core.public_coherence import Site

SIZE_BANDS = ((1, 1), (2, 4), (5, 19), (20, None))
DISTANCE_BANDS = ((0, 2), (2, 10), (10, None))
LARGE = 20
MIN_PATCHES = 5
MIN_FOUND_FOR_SEASONS = 10  # seasons are shown only from 10 found large patches
SEASONS = ("spring", "summer", "fall")


def size_name(lo: int, hi: int | None) -> str:
    """A size band's name in cells."""
    if hi is None:
        return f"{lo}+ cells"
    return f"{lo} cell" if lo == hi else f"{lo}-{hi} cells"


def distance_name(lo: int, hi: int | None) -> str:
    """A distance band's name in cells (Euclidean, so a band can hold 2.24 or 2.83)."""
    if hi is None:
        return f"over {lo} cells"
    return f"up to {hi} cells" if lo == 0 else f"over {lo} to {hi} cells"


def patch_distance(labels: np.ndarray, n: int, prior: np.ndarray, reach: int = 10) -> np.ndarray:
    """Per cell, its patch's distance in cells to 2001-2019 loss outside that patch.

    Missing prior-loss values count as lost, as the watch's forest mask
    treats them. A patch's own cells are left out: a 2020 clearing cell may
    carry up to 10 % loss from other years, and counting that sliver would
    put the patch at distance 0 from itself. Loss under a neighbouring
    patch still counts. Each patch is measured in a window ``reach`` + 1
    cells past its edges, which holds every loss cell within ``reach``;
    a patch with none there is beyond ``reach`` (infinity). Cells outside
    every patch are infinity too: only patch values are read.
    """
    from scipy import ndimage

    from understory_core.later_clearing import PRIOR_LOSS_SHARE

    lossy = np.nan_to_num(prior, nan=1.0) > PRIOR_LOSS_SHARE
    out = np.full(labels.shape, np.inf)
    pad = reach + 1
    for index, box in enumerate(ndimage.find_objects(labels, max_label=n), start=1):
        if box is None:
            continue
        rows = slice(max(box[0].start - pad, 0), min(box[0].stop + pad, labels.shape[0]))
        cols = slice(max(box[1].start - pad, 0), min(box[1].stop + pad, labels.shape[1]))
        own = labels[rows, cols] == index
        other = lossy[rows, cols] & ~own
        if not other.any():
            continue
        nearest = ndimage.distance_transform_edt(~other)
        out[rows, cols][own] = float(np.min(np.asarray(nearest)[own]))
    return out


def patches(cleared: np.ndarray) -> tuple[np.ndarray, int]:
    """Label eight-way connected patches of cleared cells; 0 is background."""
    from scipy import ndimage

    result = cast(tuple[np.ndarray, int], ndimage.label(cleared, structure=np.ones((3, 3), bool)))
    return np.asarray(result[0]), int(result[1])


def patch_table(
    labels: np.ndarray, n: int, first: np.ndarray, watched: np.ndarray, distance: np.ndarray
) -> dict[str, np.ndarray]:
    """Per patch: size, watched and flagged cells, earliest flagged season, nearest distance.

    ``first`` is -1 on cells the watch does not cover or never flagged;
    ``watched`` marks the cells it covers.
    """
    from scipy import ndimage

    index = np.arange(1, n + 1)
    size = np.bincount(labels.ravel(), minlength=n + 1)[1:]
    n_watched = np.bincount(labels.ravel(), weights=watched.ravel(), minlength=n + 1)[1:]
    n_flagged = np.bincount(labels.ravel(), weights=(first >= 0).ravel(), minlength=n + 1)[1:]
    flagged = np.where(first >= 0, first, 99).astype(np.float64)
    earliest = np.asarray(ndimage.minimum(flagged, labels, index), dtype=np.float64)
    nearest = np.asarray(ndimage.minimum(distance, labels, index), dtype=np.float64)
    season = np.where(earliest >= 99, -1, earliest).astype(np.int8)
    return {
        "size": size,
        "watched": n_watched.astype(np.int64),
        "flagged": n_flagged.astype(np.int64),
        "season": season,
        "distance": nearest,
    }


def in_band(values: np.ndarray, lo: float, hi: float | None, *, inclusive_low: bool) -> np.ndarray:
    """Values inside a band; the low edge counts for sizes, not for distances."""
    low = values >= lo if inclusive_low else values > lo
    if lo == 0:
        low = values >= 0
    return low & (values <= hi) if hi is not None else low


def found_share(
    table: dict[str, np.ndarray], mask: np.ndarray, cell_rate: float | None = None
) -> dict[str, Any]:
    """Patches in a group, and how the watch did on those it covers.

    A patch is found if any watched cell is flagged, so a big patch has
    more chances than a small one even if every cell is equally likely to
    be flagged. ``cell_rate`` is that site-wide chance; with it, the result
    also gives the share expected under independent cells, 1-(1-p)^cells,
    and the share of the group's watched cells actually flagged.
    """
    covered = mask & (table["watched"] > 0)
    out: dict[str, Any] = {
        "patches": int(mask.sum()),
        "patches the watch covers": int(covered.sum()),
    }
    if covered.any():
        out["share found"] = round(float((table["season"][covered] >= 0).mean()), 4)
        cells = table["watched"][covered]
        out["share of watched cells flagged"] = round(
            float(table["flagged"][covered].sum() / cells.sum()), 4
        )
        if cell_rate is not None:
            expected = 1.0 - (1.0 - cell_rate) ** cells
            out["share found if cells were independent"] = round(float(expected.mean()), 4)
    return out


def season_split(season: np.ndarray, mask: np.ndarray) -> dict[str, Any]:
    """Among found patches in a group, the share first flagged in each season."""
    found = mask & (season >= 0)
    n = int(found.sum())
    out: dict[str, Any] = {"found patches": n}
    if n:
        for i, name in enumerate(SEASONS):
            out[name] = round(float((season[found] == i).mean()), 4)
    return out


def summarize(table: dict[str, np.ndarray]) -> dict[str, Any]:
    """Size, remoteness and timing summary for one site's patches."""
    size, season, distance = table["size"], table["season"], table["distance"]
    cells = int(size.sum())
    watched = int(table["watched"].sum())
    cell_rate = float(table["flagged"].sum() / watched) if watched else None
    by_size = {}
    for lo, hi in SIZE_BANDS:
        mask = in_band(size, lo, hi, inclusive_low=True)
        by_size[size_name(lo, hi)] = {
            **found_share(table, mask, cell_rate),
            "share of cleared cells": round(float(size[mask].sum() / cells), 4) if cells else None,
        }
    large = size >= LARGE
    by_distance = {
        distance_name(lo, hi): found_share(
            table, large & in_band(distance, lo, hi, inclusive_low=False)
        )
        for lo, hi in DISTANCE_BANDS
    }
    return {
        "patches": int(len(size)),
        "cleared cells": cells,
        "watched cleared cells": watched,
        "share of watched cleared cells flagged": (
            round(cell_rate, 4) if cell_rate is not None else None
        ),
        "by size": by_size,
        f"{LARGE}+ cell patches by distance to 2001-2019 loss": by_distance,
        f"{LARGE}+ cell patches, first season flagged": season_split(season, large),
    }


def site_clearing_patches(site: Site) -> dict[str, Any]:
    """Patch summary for one site."""
    from understory_core.confirm_watch import first_flag_season
    from understory_core.two_signal_sequential import site_signals

    data = site_signals(site)
    if "status" in data:
        return data
    forest = data["forest"]
    first = np.where(forest, first_flag_season(data["signals"], forest), -1)
    # Whole 2020 clearings, before the watch's forest mask cuts them where they
    # cross earlier loss or radar no-data; detection is measured on watched cells.
    labels, n = patches(data["cleared-any"])
    distance = patch_distance(labels, n, data["prior"])
    table = patch_table(labels, n, first, data["cleared"], distance)
    return {"site": site.name, **summarize(table)}


def check_prediction(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Score the three committed predictions against the run."""
    large_name = size_name(LARGE, None)
    a = []
    for r in rows:
        big, single = r["by size"][large_name], r["by size"][size_name(1, 1)]
        big_found, single_found = big.get("share found"), single.get("share found")
        # The committed gate: at least 10 large patches. "share found" exists
        # only where the watch covers some, so a site it covers none of is
        # listed as untestable rather than crashing or dropping out.
        if big["patches"] >= 10 and single_found is not None:
            if big_found is None:
                a.append({"site": r["site"], "held": None, "note": "the watch covers none"})
            else:
                a.append({"site": r["site"], "held": big_found >= 2 * single_found})
    b, c = [], []
    for r in rows:
        if r["site"] not in ("guatemala-peten", "honduras-moskitia"):
            continue
        dist = r[f"{LARGE}+ cell patches by distance to 2001-2019 loss"]
        near, far = dist[distance_name(0, 2)], dist[distance_name(10, None)]
        covered = (near.get("patches the watch covers", 0), far.get("patches the watch covers", 0))
        if min(covered) >= MIN_PATCHES:
            b.append({"site": r["site"], "held": far["share found"] >= near["share found"]})
        else:
            b.append({"site": r["site"], "held": None, "note": "too few patches to test"})
        split = r[f"{LARGE}+ cell patches, first season flagged"]
        if split["found patches"] >= MIN_FOUND_FOR_SEASONS:
            held = split["summer"] > max(split["spring"], split["fall"])
            c.append({"site": r["site"], "held": held})
        else:
            c.append({"site": r["site"], "held": None, "note": "too few patches to test"})
    # Added after review, not part of the committed prediction: (a) is close to
    # guaranteed by the any-cell rule, so compare large patches with what
    # independent cells at the site-wide rate would give.
    beyond = []
    for r in rows:
        big = r["by size"][large_name]
        expected = big.get("share found if cells were independent")
        if big.get("patches the watch covers", 0) >= 10 and expected is not None:
            beyond.append(
                {
                    "site": r["site"],
                    "found": big["share found"],
                    "if cells were independent": expected,
                }
            )
    return {
        "(a)": a,
        "(b)": b,
        "(c)": c,
        "large patches against independent cells (added after review)": beyond,
    }


TABLE_START = "<!-- patch-table:start -->"
TABLE_END = "<!-- patch-table:end -->"
PLACES = {
    "guatemala-peten": "Petén, Guatemala",
    "honduras-moskitia": "Mosquitia, Honduras",
    "amazon-para": "Pará, Brazil",
    "bolivia-chiquitania": "Chiquitania, Bolivia",
    "sumatra-riau": "Riau, Indonesia",
    "central-kalimantan": "Central Kalimantan, Indonesia",
    "congo-basin": "Congo basin, DRC",
    "oregon-coast-range": "Oregon, USA",
    "eastern-woodland": "Virginia, USA",
    "georgia-pine": "Georgia, USA",
    "alberta-boreal": "Alberta, Canada",
    "sweden-boreal": "Boreal Sweden",
}


def render_table(rows: list[dict[str, Any]]) -> str:
    """The doc's results table, Central American sites first, from the result rows."""
    from understory_core.pilot_report import _pct

    big, one = size_name(LARGE, None), size_name(1, 1)
    lines = [
        "| Site | 2020 patches | 20+ cell patches | Their share of 2020 clearing "
        "| 20+ found | 20+ found if cells were independent "
        "| Cells flagged: 1-cell patches | Cells flagged: 20+ patches "
        "| Found 20+ first seen in spring / summer / fall |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    ok = {r["site"]: r for r in rows if "status" not in r}
    for name in [n for n in PLACES if n in ok]:
        r = ok[name]
        s = r["by size"]
        split = r[f"{LARGE}+ cell patches, first season flagged"]
        seasons = (
            " / ".join(_pct(split[x]) for x in SEASONS)
            if split["found patches"] >= MIN_FOUND_FOR_SEASONS
            else "–"
        )
        lines.append(
            f"| {PLACES[name]} | {r['patches']:,} | {s[big]['patches']} "
            f"| {_pct(s[big]['share of cleared cells'])} "
            f"| {_pct(s[big].get('share found'))} "
            f"| {_pct(s[big].get('share found if cells were independent'))} "
            f"| {_pct(s[one].get('share of watched cells flagged'))} "
            f"| {_pct(s[big].get('share of watched cells flagged'))} | {seasons} |"
        )
    return "\n".join(lines)


def replace_table(doc: str, table: str) -> str:
    """Put ``table`` between the doc's table markers."""
    start, end = doc.index(TABLE_START) + len(TABLE_START), doc.index(TABLE_END)
    return doc[:start] + "\n" + table + "\n" + doc[end:]


def main(argv: list[str] | None = None) -> int:
    """Which 2020 clearing patches the radar watch sees, by size, remoteness and season."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.public_coherence import SITES, SOURCES

    parser = argparse.ArgumentParser(prog="understory-clearing-patches", description=main.__doc__)
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    parser.add_argument("--doc", type=Path, default=Path("docs/CLEARING_PATCHES.md"))
    parser.add_argument(
        "--table-only", action="store_true", help="rewrite the doc table from the last run"
    )
    args = parser.parse_args(argv)
    out = args.dir / "clearing-patches.json"
    if args.table_only:
        rows = json.loads(out.read_text())["sites"]
        args.doc.write_text(replace_table(args.doc.read_text(), render_table(rows)))
        print(f"wrote {args.doc}")
        return 0
    order = [s["site"] for s in json.loads((args.dir / "summary.json").read_text())["sites"]]
    rows = []
    for name in order:
        result = site_clearing_patches(SITES[name])
        rows.append(result)
        print(f"{name:20s} {json.dumps(result)}", flush=True)
    ok = [r for r in rows if "status" not in r]
    out.write_text(
        json.dumps(
            {
                "watch": "cleaned two-signal season watch, 1 % yearly budget (section 4.19)",
                "patch": "eight-way connected cells Hansen marks as cleared in 2020, ~90 m grid",
                "found": "at least one cell of the patch flagged in 2020",
                "distance": "cells from the patch's nearest cell to a cell with over 5 % "
                "of its area lost in 2001-2019",
                "sites": rows,
                "prediction": check_prediction(ok),
                "sources": {
                    **SOURCES,
                    "patch features": {
                        "name": "Sesnie et al. 2017",
                        "citation": "Sesnie, S. E., et al. (2017). A spatio-temporal analysis of "
                        "forest loss related to cocaine trafficking in Central America. "
                        "Environmental Research Letters 12, 054015",
                        "url": "https://doi.org/10.1088/1748-9326/aa6fff",
                    },
                },
            },
            indent=2,
        )
        + "\n"
    )
    print(f"wrote {out}")
    if args.doc.exists():
        args.doc.write_text(replace_table(args.doc.read_text(), render_table(rows)))
        print(f"wrote {args.doc}")
    return 0
