"""Does terrain change what the no-label watch finds?

A side-looking radar sees slopes unevenly. Slopes facing the sensor have
a small local incidence angle: their ground is compressed into fewer
image cells, so each cell mixes more ground. Slopes facing away have a
large one: less signal returns, and coherence is noisier. NISAR looks to
one side only, so a monitor of hilly forest has to know whether its
alerts depend on which way the ground faces.

The coherence data set gives each Sentinel-1 pass's local incidence angle
on the same grid as the coherence, but not which pass each seasonal
coherence value came from. This module takes each cell's mean local
incidence over the passes that cover it, splits the watched forest into
slopes facing the radar (under 30 degrees), level ground (30-45) and
slopes facing away (45 and over), and asks:

1. does section 4.19's no-label watch, run once over the whole forest,
   find clearings and raise false alarms at the same rate on each class?
2. does giving each class its own threshold and budget change that?

Labels are used only to score the result.

The local incidence angle mixes two things: the slope of the ground and
where the cell sits across the radar's strip. On flat ground Sentinel-1's
wide-swath mode already sees from about 29 degrees at the near edge to 46
at the far edge, so fixed cut-offs at 30 and 45 put flat forest at the
strip's edges into the tilted classes. To separate the two, each pass's
angle layer is fitted with a plane over its tile (the smooth change across
the strip) and the classes are also formed from what is left, the part
due to the ground's own tilt: under -7.5 degrees, -7.5 to 7.5, and 7.5 or
more, the same 15-degree band as 30-45 around its middle.
"""

from __future__ import annotations

import re
from typing import Any

import numpy as np

from understory_core.public_coherence import Site

CLASSES = {"facing the radar": (0.0, 30.0), "level": (30.0, 45.0), "facing away": (45.0, 91.0)}
# The same classes on the angle left after each pass's flat-ground trend is removed.
OFFSET_CLASSES = {
    "facing the radar": (-90.0, -7.5),
    "level": (-7.5, 7.5),
    "facing away": (7.5, 90.0),
}
WATCH = "both cleaned-watch"
MIN_CELLS = 50  # cleared cells needed to report a class's recall
MIN_SHARE = 0.02  # forest share a class needs to get its own threshold


def incidence_classes(
    incidence: np.ndarray,
    watched: np.ndarray,
    classes: dict[str, tuple[float, float]] = CLASSES,
) -> dict[str, np.ndarray]:
    """Watched cells in each local-incidence class; cells with no pass are left out."""
    out = {}
    with np.errstate(invalid="ignore"):
        for name, (lo, hi) in classes.items():
            out[name] = watched & (incidence >= lo) & (incidence < hi)
    return out


def class_scores(
    flagged: np.ndarray, classes: dict[str, np.ndarray], stable: np.ndarray, cleared: np.ndarray
) -> dict[str, dict[str, Any]]:
    """Share of forest, false alarms and (with enough clearings) recall per class."""
    total = sum(int(c.sum()) for c in classes.values())
    out: dict[str, dict[str, Any]] = {}
    for name, cells in classes.items():
        n_stable = int((cells & stable).sum())
        n_cleared = int((cells & cleared).sum())
        row: dict[str, Any] = {
            "share of forest": round(float(cells.sum() / total), 4) if total else 0.0,
            "cleared cells": n_cleared,
        }
        if n_stable:
            row["false alarms on stable forest"] = round(float(flagged[cells & stable].mean()), 4)
        if n_cleared >= MIN_CELLS:
            row["2020 clearings found"] = round(float(flagged[cells & cleared].mean()), 4)
        out[name] = row
    return out


def pass_names(site: Site) -> list[str]:
    """The Sentinel-1 passes (such as ``035A``) with a local incidence layer on the site's tile."""
    import requests

    from understory_core.public_coherence import GSSIC_BASE, gssic_tile

    tile = gssic_tile(site.lat_top, site.lon_left)
    bucket, prefix = GSSIC_BASE.split("/data/", 1)
    reply = requests.get(
        f"{bucket}/", params={"list-type": "2", "prefix": f"data/{prefix}/{tile}/"}, timeout=60
    )
    reply.raise_for_status()
    return sorted(set(re.findall(rf"{tile}_(\w+?)_inc\.tif", reply.text)))


def tilt_offset(angle: np.ndarray) -> np.ndarray:
    """One pass's local incidence minus a plane fitted to it, in degrees.

    The plane is the smooth change of viewing angle across the radar's strip
    (and the slight slant of the satellite's track); what is left is the
    part due to the ground's own tilt. Cells the pass does not cover
    (angle 0 or less, or not a number) are NaN.
    """
    covered = np.isfinite(angle) & (angle > 0)
    out = np.full(angle.shape, np.nan)
    if covered.sum() < 3:
        return out
    rows, cols = np.nonzero(covered)
    design = np.column_stack([np.ones(rows.size), cols, rows]).astype(np.float64)
    coef, *_ = np.linalg.lstsq(design, angle[covered].astype(np.float64), rcond=None)
    out[covered] = angle[covered] - design @ coef
    return out


def read_incidence_layers(site: Site) -> tuple[np.ndarray, np.ndarray]:
    """Mean local incidence and mean tilt offset over the passes covering each cell."""
    import rasterio

    from understory_core.public_coherence import GSSIC_BASE, TILE_PX, gssic_tile

    tile = gssic_tile(site.lat_top, site.lon_left)
    angle_sum = np.zeros((TILE_PX, TILE_PX))
    offset_sum = np.zeros((TILE_PX, TILE_PX))
    count = np.zeros((TILE_PX, TILE_PX))
    for name in pass_names(site):
        with rasterio.open(f"/vsicurl/{GSSIC_BASE}/{tile}/{tile}_{name}_inc.tif") as src:
            angle = src.read(1).astype(np.float64)
        if angle.shape != (TILE_PX, TILE_PX):
            raise ValueError(f"unexpected incidence shape {angle.shape} for {site.name}")
        covered = angle > 0
        angle_sum[covered] += angle[covered]
        offset_sum[covered] += tilt_offset(angle)[covered]
        count[covered] += 1
    with np.errstate(invalid="ignore", divide="ignore"):
        return (
            np.where(count > 0, angle_sum / count, np.nan),
            np.where(count > 0, offset_sum / count, np.nan),
        )


def read_local_incidence(site: Site) -> np.ndarray:
    """Each cell's mean local incidence angle, in degrees, over the passes that cover it."""
    import rasterio

    from understory_core.public_coherence import GSSIC_BASE, TILE_PX, gssic_tile

    tile = gssic_tile(site.lat_top, site.lon_left)
    total = np.zeros((TILE_PX, TILE_PX))
    count = np.zeros((TILE_PX, TILE_PX))
    for name in pass_names(site):
        with rasterio.open(f"/vsicurl/{GSSIC_BASE}/{tile}/{tile}_{name}_inc.tif") as src:
            angle = src.read(1).astype(np.float64)
        if angle.shape != (TILE_PX, TILE_PX):
            raise ValueError(f"unexpected incidence shape {angle.shape} for {site.name}")
        covered = angle > 0
        total[covered] += angle[covered]
        count[covered] += 1
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(count > 0, total / count, np.nan)


def site_terrain_watch(site: Site) -> dict[str, Any]:
    """The no-label watch scored by local incidence class, with one or per-class thresholds."""
    from understory_core.two_signal_sequential import site_signals

    inputs = site_signals(site)
    if "status" in inputs:
        return inputs
    forest = inputs["forest"]
    incidence, offset = read_incidence_layers(site)
    by_angle = score_classes(inputs, incidence_classes(incidence, forest))
    watched = by_angle.pop("watched")
    by_tilt = score_classes(inputs, incidence_classes(offset, forest, OFFSET_CLASSES))
    by_tilt.pop("watched")
    return {
        "site": site.name,
        "passes": pass_names(site),
        "forest cells with incidence": int(watched.sum()),
        "local incidence, degrees (5th, 50th, 95th percentile)": [
            round(float(v), 1) for v in np.nanpercentile(incidence[watched], [5, 50, 95])
        ],
        "tilt offset, degrees (5th, 50th, 95th percentile)": [
            round(float(v), 1) for v in np.nanpercentile(offset[watched], [5, 50, 95])
        ],
        **by_angle,
        "with the strip's angle removed": by_tilt,
    }


def score_classes(inputs: dict[str, Any], classes: dict[str, np.ndarray]) -> dict[str, Any]:
    """The watch with one threshold and with a threshold per class, scored by class."""
    from understory_core.two_signal_sequential import sequential_flags

    forest, stable, cleared = inputs["forest"], inputs["stable"], inputs["cleared"]
    watched = np.zeros_like(forest)
    for cells in classes.values():
        watched |= cells
    one = sequential_flags(inputs["signals"], watched)[WATCH]
    own = np.zeros_like(forest)
    split = {}
    for name, cells in classes.items():
        if cells.sum() >= MIN_SHARE * watched.sum():
            own |= sequential_flags(inputs["signals"], cells)[WATCH]
            split[name] = True
    rest = watched.copy()
    for name, cells in classes.items():
        if name in split:
            rest &= ~cells
    if rest.any():  # small classes keep a shared threshold among themselves
        own |= sequential_flags(inputs["signals"], rest)[WATCH]
    return {
        "watched": watched,
        "classes with their own threshold": list(split),
        "one threshold": {
            "2020 clearings found": round(float(one[watched & cleared].mean()), 4),
            "false alarms on stable forest": round(float(one[watched & stable].mean()), 4),
            "by class": class_scores(one, classes, stable, cleared),
        },
        "a threshold per class": {
            "2020 clearings found": round(float(own[watched & cleared].mean()), 4),
            "false alarms on stable forest": round(float(own[watched & stable].mean()), 4),
            "by class": class_scores(own, classes, stable, cleared),
        },
    }


def main(argv: list[str] | None = None) -> int:
    """Score the no-label watch by which way the ground faces the radar, at every site."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.public_coherence import SITES, SOURCES

    parser = argparse.ArgumentParser(prog="understory-terrain-watch", description=main.__doc__)
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    parser.add_argument(
        "--sites", nargs="*", help="run only these sites and keep the others from the last run"
    )
    args = parser.parse_args(argv)
    summary = json.loads((args.dir / "summary.json").read_text())
    out = args.dir / "terrain-watch.json"
    kept = {}
    if args.sites and out.exists():
        kept = {s["site"]: s for s in json.loads(out.read_text())["sites"]}
    rows = []
    for row in summary["sites"]:
        if args.sites and row["site"] not in args.sites:
            if row["site"] in kept:
                rows.append(kept[row["site"]])
            continue
        result = site_terrain_watch(SITES[row["site"]])
        rows.append(result)
        print(f"{row['site']:20s} {result.get('status') or result['one threshold']}", flush=True)
    out.write_text(
        json.dumps(
            {
                "watch": "cleaned two-signal season watch, 1 % yearly budget (section 4.19)",
                "local incidence": "mean over the Sentinel-1 passes covering each cell, "
                "from the coherence data set's per-pass incidence layers",
                "classes": {k: list(v) for k, v in CLASSES.items()},
                "tilt offset": "each pass's local incidence minus a plane fitted to that "
                "pass over the tile (the change of viewing angle across the strip), "
                "averaged over the passes covering each cell",
                "tilt classes": {k: list(v) for k, v in OFFSET_CLASSES.items()},
                "min cleared cells for recall": MIN_CELLS,
                "min forest share for its own threshold": MIN_SHARE,
                "sites": rows,
                "sources": SOURCES,
            },
            indent=2,
        )
        + "\n"
    )
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
