"""What the land looked like after a large 2020 clearing the radar watch missed.

``docs/CLEARING_PATCHES.md`` found that at Petén the section 4.19 cleaned
watch misses about half of the large 2020 clearings (20+ cells, about
16 ha) while at Mosquitia it finds nearly all, that winter timing does not
explain the gap, and that Petén's missed large patches stand out less from
forest in the radar than its found ones. ``miss_anatomy`` showed, cell by
cell and for another watch (a fixed 1 % false-alarm rate) on cells
WorldCover mapped as tree cover in 2020, that loss the watch misses is far
more often still mapped as tree cover by ESA WorldCover 2021.

This module asks the same question patch by patch, so a few big patches
cannot carry the result. For each large patch it takes the watched cells
(forest with at most 5 % earlier loss) and gives:

* the share that WorldCover 2021 maps as tree cover (a canopy that closed
  again, or was never fully opened);
* the mean share of each cell's 30 m pixels that Hansen marks lost in 2020
  (a low share means the cell was only partly cleared);
* the mean Hansen 2000 tree cover.

It reports the median of each over found and over missed patches, with
lone cleared cells as a reference. WorldCover 2021 (v200) uses a newer
algorithm than 2020 (v100); only the 2021 map is used here, so the method
change does not enter.

Per site and per group only: no coordinates, no patch list.

Prediction, committed before the run:

(a) At Petén, missed large patches have a higher median share of watched
    cells mapped as tree cover in WorldCover 2021 than found large patches.
    The cell-level split in ``miss_anatomy`` (90 % against 46 %, another
    watch and cell subset) makes this likely; the test is whether it holds
    per patch.
(b) At Petén, missed large patches have a lower median 2020 loss share
    than found large patches.
(c) Watched cells of Petén's large patches are mapped as tree cover in
    2021 more often than watched cells of Mosquitia's large patches.

Scoring note added after review: (c) is a cell-weighted mean, so the
biggest patches count most; (b) is scored as committed, with the gap
recorded, and a gap under ``NO_DIFFERENCE`` is read in the write-up as no
difference. All cells here are at least half cleared by Hansen's 2020
record, so (b) cannot speak to cells cleared less than that.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from understory_core.public_coherence import Site

TREE_COVER = 10  # WorldCover class code
NO_DATA = 0  # WorldCover class code for no data
MIN_PATCHES = 10
MIN_CELLS = 50
MEASURES = ("tree cover 2021", "2020 loss share", "2000 tree cover")
NO_DIFFERENCE = 0.02  # a found/missed gap under 2 points is read as no difference


def patch_means(labels: np.ndarray, n: int, values: np.ndarray) -> np.ndarray:
    """Mean of ``values`` over each label 1..n's cells; NaN where a label has none.

    ``labels`` is 0 outside the cells to count. NaN values are left out.
    """
    flat = labels.ravel()
    v = values.ravel().astype(float)
    ok = np.isfinite(v) & (flat > 0)
    sums = np.bincount(flat[ok], weights=v[ok], minlength=n + 1)
    counts = np.bincount(flat[ok], minlength=n + 1).astype(float)
    with np.errstate(invalid="ignore", divide="ignore"):
        return sums / counts


def median_of(values: np.ndarray, minimum: int = MIN_PATCHES) -> float | None:
    """Median of the finite values, or None below ``minimum`` of them."""
    finite = values[np.isfinite(values)]
    return round(float(np.median(finite)), 4) if finite.size >= minimum else None


def cell_mean(values: np.ndarray, mask: np.ndarray) -> float | None:
    """Mean over the masked finite cells, or None below MIN_CELLS of them."""
    sample = values[mask & np.isfinite(values)]
    return round(float(sample.mean()), 4) if sample.size >= MIN_CELLS else None


def site_patch_cover(site: Site) -> dict[str, Any]:
    """Land cover after 2020 for found and missed large clearings at one site."""
    from understory_core.clearing_patches import LARGE, patches
    from understory_core.confirm_watch import first_flag_season
    from understory_core.public_coherence import read_worldcover
    from understory_core.two_signal_sequential import site_signals

    data = site_signals(site)
    if "status" in data:
        return data
    forest, watched = data["forest"], data["cleared"]
    labels, n = patches(data["cleared-any"])
    size = np.bincount(labels.ravel(), minlength=n + 1)
    size[0] = 0
    cell_size = size[labels]
    cover = read_worldcover(site, 2021)
    mapped = cover != NO_DATA
    tree = np.where(mapped, (cover == TREE_COVER).astype(float), np.nan)
    layers = {
        "tree cover 2021": tree,
        "2020 loss share": data["loss-2020 share"],
        "2000 tree cover": data["treecover2000"],
    }
    large = watched & (cell_size >= LARGE)
    lone = watched & (cell_size == 1)
    in_large = labels * large
    flag = np.where(forest, first_flag_season(data["signals"], forest), -1)
    found = np.zeros(n + 1, bool)
    found[np.unique(in_large[large & (flag >= 0)])] = True
    has = np.bincount(in_large.ravel(), minlength=n + 1) > 0
    has[0] = False
    groups = {"found": has & found, "missed": has & ~found}
    out: dict[str, Any] = {
        "site": site.name,
        "found large patches": int(groups["found"].sum()),
        "missed large patches": int(groups["missed"].sum()),
        "watched cells mapped by WorldCover 2021": round(float(mapped[watched].mean()), 4)
        if watched.any()
        else None,
    }
    for name, layer in layers.items():
        per_patch = patch_means(in_large, n, layer)
        out[name] = {
            "found patches, median": median_of(per_patch[groups["found"]]),
            "missed patches, median": median_of(per_patch[groups["missed"]]),
            "large-patch cells, mean": cell_mean(layer, large),
            "lone cells, mean": cell_mean(layer, lone),
        }
    return out


def check_prediction(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Score the committed predictions."""
    by = {r["site"]: r for r in rows if "status" not in r}
    peten, mosq = by.get("guatemala-peten"), by.get("honduras-moskitia")
    if not peten:
        return {"note": "Petén could not be read"}

    def compare(row: dict[str, Any], measure: str, higher: str) -> dict[str, Any]:
        f = row[measure]["found patches, median"]
        m = row[measure]["missed patches, median"]
        if f is None or m is None:
            return {"held": None, "found": f, "missed": m}
        held = m > f if higher == "missed" else m < f
        gap = round(abs(m - f), 4)
        return {"held": held, "found": f, "missed": m, "gap": gap, "too small": gap < NO_DIFFERENCE}

    p_cells = peten["tree cover 2021"]["large-patch cells, mean"]
    m_cells = mosq["tree cover 2021"]["large-patch cells, mean"] if mosq else None
    return {
        "(a)": compare(peten, "tree cover 2021", "missed"),
        "(b)": compare(peten, "2020 loss share", "found"),
        "(c)": {
            "held": None if p_cells is None or m_cells is None else p_cells > m_cells,
            "Petén": p_cells,
            "Mosquitia": m_cells,
        },
    }


TABLE_START = "<!-- cover-table:start -->"
TABLE_END = "<!-- cover-table:end -->"


def render_table(rows: list[dict[str, Any]]) -> str:
    """Found and missed large patches: tree cover in 2021, 2020 loss share, 2000 tree cover."""
    from understory_core.clearing_patches import PLACES

    def pct(value: float | None) -> str:
        return "–" if value is None else f"{round(value * 100)} %"

    def tc(value: float | None) -> str:
        return "–" if value is None else f"{round(value)}"

    def pair(row: dict[str, Any], measure: str, fmt: Any) -> str:
        m = row[measure]
        return f"{fmt(m['found patches, median'])} / {fmt(m['missed patches, median'])}"

    lines = [
        "| Site | Large patches found / missed | Tree cover in 2021: found / missed "
        "| 2020 loss share: found / missed | 2000 tree cover, %: found / missed "
        "| Tree cover in 2021: all large-patch cells / lone cells |",
        "|---|---|---|---|---|---|",
    ]
    ok = {r["site"]: r for r in rows if "status" not in r}
    for name in [n for n in PLACES if n in ok]:
        r = ok[name]
        t = r["tree cover 2021"]
        lines.append(
            f"| {PLACES[name]} "
            f"| {r['found large patches']} / {r['missed large patches']} "
            f"| {pair(r, 'tree cover 2021', pct)} "
            f"| {pair(r, '2020 loss share', pct)} "
            f"| {pair(r, '2000 tree cover', tc)} "
            f"| {pct(t['large-patch cells, mean'])} / {pct(t['lone cells, mean'])} |"
        )
    return "\n".join(lines)


def write_table(doc_path: Any, rows: list[dict[str, Any]]) -> None:
    """Put the cover table between its markers in the doc."""
    doc = doc_path.read_text()
    start, end = doc.index(TABLE_START) + len(TABLE_START), doc.index(TABLE_END)
    doc_path.write_text(doc[:start] + "\n" + render_table(rows) + "\n" + doc[end:])
    print(f"wrote {doc_path}")


def main(argv: list[str] | None = None) -> int:
    """What the land looked like in 2021 after large 2020 clearings the watch found or missed."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.public_coherence import SITES, SOURCES, WORLDCOVER_ROOT

    parser = argparse.ArgumentParser(prog="understory-patch-cover", description=main.__doc__)
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    parser.add_argument("--doc", type=Path, default=Path("docs/CLEARING_PATCHES.md"))
    parser.add_argument(
        "--table-only", action="store_true", help="rewrite the doc table from the last run"
    )
    args = parser.parse_args(argv)
    out = args.dir / "patch-cover.json"
    if args.table_only:
        write_table(args.doc, json.loads(out.read_text())["sites"])
        return 0
    order = [s["site"] for s in json.loads((args.dir / "summary.json").read_text())["sites"]]
    rows = []
    for name in order:
        result = site_patch_cover(SITES[name])
        rows.append(result)
        print(f"{name:20s} {json.dumps(result)[:160]}", flush=True)
    out.write_text(
        json.dumps(
            {
                "large patches": "eight-way patches of 2020-cleared cells with 20+ cells "
                "(clearing-patches.json); measures are over each patch's watched cells",
                "found": "any watched cell flagged by the section 4.19 cleaned watch",
                "tree cover 2021": "share of watched cells ESA WorldCover 2021 (v200) maps as "
                "tree cover, majority class per cell; no-data cells left out",
                "2020 loss share": "mean share of a cell's 30 m pixels Hansen marks lost in 2020",
                "2000 tree cover": "mean Hansen 2000 tree cover, %",
                "medians": f"over patches; groups under {MIN_PATCHES} patches are null",
                "prediction scoring": "as committed; the gap and a 'too small' flag (under "
                f"{NO_DIFFERENCE:.2f}) were added after review, and (c) is a cell-weighted mean",
                "cell means": f"over cells; groups under {MIN_CELLS} cells are null",
                "sites": rows,
                "prediction": check_prediction(rows),
                "sources": {
                    **SOURCES,
                    "land_cover_2021": {
                        "name": "ESA WorldCover 2021 v200",
                        "citation": "Zanaga et al. 2022, doi:10.5281/zenodo.7254221",
                        "license": "CC BY 4.0",
                        "url": f"{WORLDCOVER_ROOT}/v200/2021/map",
                    },
                },
            },
            indent=2,
        )
        + "\n"
    )
    print(f"wrote {out}")
    if args.doc.exists() and TABLE_START in args.doc.read_text():
        write_table(args.doc, rows)
    return 0
