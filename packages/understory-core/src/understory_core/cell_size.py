"""How much of a year's forest loss fills the cells a radar sees, at each cell size.

Every detection result in the whitepaper scores ~90 m cells at least half
cleared in 2020. Loss in cells cleared less than that is mostly invisible
(section 4.4), so the cell size sets a ceiling before any detector runs.
This module measures that ceiling from the Hansen map alone, with no
radar: it reads the 2020 loss at its native ~30 m, groups the pixels into
square cells of 2, 3, 4, 6 and 8 pixels on a side (about 56, 83, 111, 167
and 222 m at the equator) and reports, for each size, the share of the
year's loss area that lies in cells at least half lost and at least three
quarters lost in 2020.

The coherence grid used everywhere else is 3 arcseconds, about 3.3 Hansen
pixels, so it sits between the 3- and 4-pixel cells. NISAR's 20 m posting is finer
than the finest cell Hansen allows here; the 2-pixel cell is a lower bound
on what it would gain.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import rasterio
from rasterio.windows import from_bounds

from understory_core.public_coherence import HANSEN_BASE, Site, _vsicurl, hansen_tile

FACTORS = (2, 3, 4, 6, 8)
PIXEL_DEGREES = 0.00025
METRES_PER_DEGREE = 111_320.0
LOSS_YEAR = 20  # Hansen lossyear code for 2020
MOSTLY, NEARLY_ALL = 0.5, 0.75


def read_loss_2020(site: Site) -> np.ndarray:
    """The site's 2020 loss at Hansen's native ~30 m, as a boolean grid."""
    west, south, east, north = site.bounds
    tile = hansen_tile(north - 1e-6, west + 1e-6)
    url = f"{HANSEN_BASE}/Hansen_GFC-2023-v1.11_lossyear_{tile}.tif"
    with rasterio.open(_vsicurl(url)) as src:
        window = (
            from_bounds(west, south, east, north, transform=src.transform)
            .round_offsets()
            .round_lengths()
        )
        return src.read(1, window=window) == LOSS_YEAR


def block_share(lost: np.ndarray, factor: int) -> np.ndarray:
    """Share of each factor-by-factor block's pixels that were lost; ragged edges dropped."""
    rows, cols = (n - n % factor for n in lost.shape)
    blocks = lost[:rows, :cols].reshape(rows // factor, factor, cols // factor, factor)
    return blocks.mean(axis=(1, 3))


def loss_in_full_cells(lost: np.ndarray, factor: int) -> dict[str, float | None]:
    """Share of the lost pixels that sit in cells at least half and three-quarters lost."""
    share = block_share(lost, factor)
    pixels = share * factor * factor
    total = float(pixels.sum())
    if total == 0:
        return {"at least half lost": None, "at least three quarters lost": None}
    return {
        "at least half lost": round(float(pixels[share >= MOSTLY].sum() / total), 4),
        "at least three quarters lost": round(float(pixels[share >= NEARLY_ALL].sum() / total), 4),
    }


def site_cells(site: Site) -> dict[str, Any]:
    """Each cell size's share of the site's 2020 loss in mostly lost cells."""
    lost = read_loss_2020(site)
    _, south, _, north = site.bounds
    pixel_km2 = (PIXEL_DEGREES * METRES_PER_DEGREE / 1000) ** 2 * np.cos(
        np.radians((south + north) / 2)
    )
    out: dict[str, Any] = {
        "site": site.name,
        "2020 loss, km2": round(float(lost.sum() * pixel_km2), 1),
        "by cell size": {},
    }
    for factor in FACTORS:
        metres = round(factor * PIXEL_DEGREES * METRES_PER_DEGREE)
        out["by cell size"][f"{metres} m"] = {"pixels": factor, **loss_in_full_cells(lost, factor)}
    return out


def main(argv: list[str] | None = None) -> int:
    """Share of each site's 2020 loss in mostly lost cells, by cell size."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.public_coherence import SITES, SOURCES

    parser = argparse.ArgumentParser(prog="understory-cell-size", description=main.__doc__)
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    args = parser.parse_args(argv)
    summary = json.loads((args.dir / "summary.json").read_text())
    rows = []
    for row in summary["sites"]:
        result = site_cells(SITES[row["site"]])
        rows.append(result)
        half = [v["at least half lost"] for v in result["by cell size"].values()]
        print(f"{row['site']:20s} half lost {half}", flush=True)
    out = args.dir / "cell-size.json"
    out.write_text(
        json.dumps(
            {
                "loss": "Hansen lossyear == 20, native 0.00025 degree pixels",
                "cell sizes": "square blocks of Hansen pixels; metres at the equator",
                "sites": rows,
                "sources": SOURCES,
            },
            indent=2,
        )
        + "\n"
    )
    print(f"wrote {out}")
    return 0
