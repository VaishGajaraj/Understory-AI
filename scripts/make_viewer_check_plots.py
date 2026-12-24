"""Plot outlines for the viewer's browser check, traced from public loss maps.

The plot page needs a plot file. Real buyers' plots are private, so this traces
patches of real tree loss (Hansen Global Forest Change 2025 v1.13) inside the
Pará study tile and adds a few points. They are places on the map, not farms:
nobody declared them and nothing here says who uses the land.

    uv run python scripts/make_viewer_check_plots.py data/scratch/viewer-check/in.geojson
    uv run understory-screen-plots data/scratch/viewer-check/in.geojson \
        --out apps/viewer/e2e/plots

The outlines and the screener's answers are committed in ``apps/viewer/e2e/plots``
so the browser check does not re-read satellite data on every run. The first
screener run on a machine reads 434 cloud maps and can take over an hour.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
import rasterio
from rasterio.features import shapes
from rasterio.windows import from_bounds
from scipy.ndimage import label
from shapely.geometry import mapping, shape
from understory_core.plot_screener import hansen_url
from understory_core.public_coherence import SITES

SITE = "amazon-para"
# Loss years (2000 + n) to trace, and how many patches of each.
YEARS = {"2015": (15, 2), "2020": (20, 3), "2021": (21, 2), "2024": (24, 2)}
# 30 m pixels: about 8 to 45 ha, big enough to see and small enough to be one clearing.
MIN_PX, MAX_PX = 90, 500
# Share of the box around a patch that it fills, so stringy patches are left out.
MIN_FILL = 0.55
# Points: three inside the tile and one east of it, which the screener must refuse.
POINTS = {
    "point-1": (-55.25, -7.25),
    "point-2": (-55.75, -7.25),
    "point-3": (-55.5, -7.75),
    "outside-1": (-54.5, -7.5),
}


def patches(years: np.ndarray, value: int, count: int, transform: Any) -> list[dict]:
    """The first ``count`` compact patches of one loss year, north to south."""
    labels, _ = label(years == value)
    sizes = np.bincount(labels.ravel())
    found = []
    for index in np.flatnonzero((sizes >= MIN_PX) & (sizes <= MAX_PX)):
        rows, cols = np.nonzero(labels == index)
        box = (np.ptp(rows) + 1) * (np.ptp(cols) + 1)
        if len(rows) / box < MIN_FILL:
            continue
        mask = (labels == index).astype(np.uint8)
        outline = next(g for g, v in shapes(mask, mask == 1, transform=transform) if v == 1)
        # One pixel of smoothing turns the 30 m staircase into a drawable outline.
        found.append(mapping(shape(outline).simplify(abs(transform.a))))
        if len(found) == count:
            break
    return found


def main(out: Path) -> None:
    site = SITES[SITE]
    with rasterio.open(f"/vsicurl/{hansen_url(site)}") as src:
        window = from_bounds(*site.bounds, transform=src.transform)
        years = src.read(1, window=window)
        transform = src.window_transform(window)
    features = []
    for year, (value, count) in YEARS.items():
        for i, geometry in enumerate(patches(years, value, count, transform), start=1):
            features.append((f"loss-{year}-{i}", geometry))
    features += [(name, {"type": "Point", "coordinates": xy}) for name, xy in POINTS.items()]
    collection = {
        "type": "FeatureCollection",
        "features": [
            {"type": "Feature", "properties": {"id": name}, "geometry": geometry}
            for name, geometry in features
        ],
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(collection, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {len(features)} plots to {out}")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
