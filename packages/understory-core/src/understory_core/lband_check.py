"""First real NISAR check: L-band forest coherence against the C-band results.

This is the step that turns the whitepaper's L-band prediction into a
measurement. It takes a 12-day GUNW coherence stack built with
``understory build-stack`` over one of the public-coherence sites, labels
every 3-arcsecond cell of that site with the same land-cover and forest-loss
classes used for the C-band analysis, and writes, for every pair:

- the L-band coherence of each class (median, mean, quartiles);
- the C-band value for the same class, season and 12-day interval, from the
  site's ``results/public-coherence/<site>.json``;
- the upper bound the prediction gives (decay time 18 times the C-band one).

Nothing here downloads NISAR data; building the stack does, with the user's
own Earthdata login. The labels are read from the same public sources as
the C-band analysis (ESA WorldCover 2020, Hansen GFC v1.11).

Caveats written into every result: the C-band year is Dec 2019 to Nov 2020
and the L-band pairs are from 2026, so `cut-during-2020` cells have had six
years to regrow; and the two coherence estimators use different windows, so
their floors differ.
"""

from __future__ import annotations

import argparse
import json
import math
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np

from understory_core.public_coherence import (
    SITES,
    TILE_PX,
    WORLDCOVER_CLASSES,
    Site,
    loss_history_masks,
    read_hansen,
    read_worldcover,
    summarize,
)

C_BAND_WAVELENGTH_CM = 5.55
L_BAND_WAVELENGTH_CM = 23.8
TAU_SCALE = (L_BAND_WAVELENGTH_CM / C_BAND_WAVELENGTH_CM) ** 2  # ~18, Zebker & Villasenor 1992
INTERVAL_DAYS = 12
TARGET_CELL_M = 80.0  # coarsen finer postings to about the 3-arcsecond label cell
MIN_CLASS_CELLS = 500
MONTH_SEASON = {
    12: "winter", 1: "winter", 2: "winter",
    3: "spring", 4: "spring", 5: "spring",
    6: "summer", 7: "summer", 8: "summer",
    9: "fall", 10: "fall", 11: "fall",
}  # fmt: skip
CAVEATS = (
    "C-band values are Sentinel-1 VV, Dec 2019 to Nov 2020; L-band pairs are NISAR, later years.",
    "cut-during-2020 cells have regrown since 2020; read them as young regrowth at L-band.",
    "The two products estimate coherence with different windows, so their floors differ.",
    "The upper bound assumes decorrelation from random motion only (tau scales with "
    "wavelength squared); wind sway and different scattering layers make it an upper bound.",
)


def site_aoi(site: Site) -> dict[str, Any]:
    """The AOI document for a site's 1-degree tile, in the form AreaOfInterest reads."""
    west, south, east, north = site.bounds
    ring = [[west, south], [east, south], [east, north], [west, north], [west, south]]
    return {
        "name": site.name,
        "description": f"1-degree public-coherence tile: {site.biome}",
        "biome": site.biome,
        "geometry": {"type": "Polygon", "coordinates": [ring]},
    }


def cell_centres(site: Site) -> tuple[np.ndarray, np.ndarray]:
    """Longitude and latitude of every 3-arcsecond cell centre, each (TILE_PX, TILE_PX)."""
    step = 1.0 / TILE_PX
    lon = site.lon_left + (np.arange(TILE_PX) + 0.5) * step
    lat = site.lat_top - (np.arange(TILE_PX) + 0.5) * step
    return np.meshgrid(lon, lat)


def _metres_per_unit(crs: str, y_mid: float) -> float:
    return 111_320.0 * math.cos(math.radians(y_mid)) if crs == "EPSG:4326" else 1.0


def sample_on_site(
    coherence: np.ndarray, x: np.ndarray, y: np.ndarray, crs: str, site: Site
) -> np.ndarray:
    """Nearest-neighbour values of a (time, y, x) stack at the site's cell centres.

    Finer postings are first block-averaged to about ``TARGET_CELL_M`` so one
    label cell reads one value of about its own size. Cells outside the
    stack, or on no-data, come back NaN. Returns (time, TILE_PX, TILE_PX).
    """
    from pyproj import Transformer

    data = np.asarray(coherence, dtype=np.float32)
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    spacing = abs(float(x[1] - x[0])) * _metres_per_unit(crs, float(np.mean(y)))
    k = max(1, round(TARGET_CELL_M / spacing))
    if k > 1:
        ny, nx = (data.shape[1] // k) * k, (data.shape[2] // k) * k
        data = data[:, :ny, :nx].reshape(data.shape[0], ny // k, k, nx // k, k)
        with np.errstate(invalid="ignore"):
            data = np.nanmean(data, axis=(2, 4)) if np.isnan(data).any() else data.mean((2, 4))
        x = x[:nx].reshape(-1, k).mean(axis=1)
        y = y[:ny].reshape(-1, k).mean(axis=1)

    lon, lat = cell_centres(site)
    if crs == "EPSG:4326":
        px, py = lon, lat
    else:
        px, py = Transformer.from_crs("EPSG:4326", crs, always_xy=True).transform(lon, lat)
    dx, dy = float(x[1] - x[0]), float(y[1] - y[0])
    ix = np.rint((px - x[0]) / dx).astype(np.int64)
    iy = np.rint((py - y[0]) / dy).astype(np.int64)
    inside = (ix >= 0) & (ix < x.size) & (iy >= 0) & (iy < y.size)
    out = np.full((data.shape[0], TILE_PX, TILE_PX), np.nan, dtype=np.float32)
    out[:, inside] = data[:, iy[inside], ix[inside]]
    out[(out < 0) | (out > 1)] = np.nan
    return out


def site_masks(site: Site) -> dict[str, dict[str, np.ndarray]]:
    """The same class masks as the C-band analysis, on the 3-arcsecond grid."""
    worldcover = read_worldcover(site)
    return {
        "loss-history": loss_history_masks(read_hansen(site)),
        "land-cover": {
            name: worldcover == code
            for code, name in WORLDCOVER_CLASSES.items()
            if (worldcover == code).sum() >= MIN_CLASS_CELLS
        },
    }


def predicted_upper_bound(class_fit: dict[str, Any]) -> float | None:
    """12-day L-band coherence if tau grew by TAU_SCALE and rho stayed as at C-band."""
    if class_fit.get("status") != "ok":
        return None
    rho, tau = float(class_fit["rho_inf"]), float(class_fit["tau_days"])
    return round((1 - rho) * math.exp(-INTERVAL_DAYS / (TAU_SCALE * tau)) + rho, 4)


def cband_reference(
    cband: dict[str, Any] | None, group: str, name: str, season: str
) -> dict[str, Any] | None:
    try:
        entry = cband["groups"][group][name]["seasons"][season]  # type: ignore[index]
    except (KeyError, TypeError):
        return None
    c12 = entry["coherence"].get(str(INTERVAL_DAYS), {})
    return {
        "season": season,
        "median": c12.get("median"),
        "mean": c12.get("mean"),
        "tau_days": entry.get("class_fit", {}).get("tau_days"),
        "predicted_lband_upper_bound": predicted_upper_bound(entry.get("class_fit", {})),
    }


def compare_pairs(
    samples: np.ndarray,
    midpoints: list[datetime],
    masks: dict[str, dict[str, np.ndarray]],
    cband: dict[str, Any] | None,
) -> list[dict[str, Any]]:
    """Per-pair L-band class statistics beside the C-band reference."""
    pairs = []
    for index, midpoint in enumerate(midpoints):
        season = MONTH_SEASON[midpoint.month]
        layer = samples[index]
        classes: dict[str, Any] = {}
        for group, group_masks in masks.items():
            for name, mask in group_masks.items():
                stats = summarize(layer, mask, shares=True)
                if stats["n"] < MIN_CLASS_CELLS:
                    continue
                entry: dict[str, Any] = {"group": group, "lband": stats}
                reference = cband_reference(cband, group, name, season)
                if reference:
                    entry["cband"] = reference
                    if reference["median"]:
                        entry["lband_over_cband_median"] = round(
                            stats["median"] / reference["median"], 2
                        )
                    bound = reference["predicted_lband_upper_bound"]
                    if bound is not None:
                        entry["within_upper_bound"] = bool(stats["median"] <= bound)
                classes[name] = entry
        pairs.append(
            {
                "midpoint": midpoint.isoformat(),
                "season": season,
                "covered_cells": int(np.isfinite(layer).sum()),
                "classes": classes,
            }
        )
    return pairs


def check_stack(store: Path, site: Site, cband_dir: Path) -> dict[str, Any]:
    """Open a built stack and compare it with the site's C-band result."""
    import xarray as xr

    dataset = xr.open_zarr(store)
    coherence = dataset["coherence"]
    crs = str(dataset.attrs.get("crs", coherence.attrs.get("crs", "unknown")))
    if crs == "unknown":
        raise ValueError(f"{store} records no CRS; rebuild it with understory build-stack")
    midpoints = [
        datetime.fromisoformat(str(np.datetime_as_string(t, unit="s")))
        for t in coherence["time"].values
    ]
    samples = sample_on_site(
        coherence.values, coherence["x"].values, coherence["y"].values, crs, site
    )
    if not np.isfinite(samples).any():
        raise ValueError(f"the stack in {store} does not overlap the {site.name} tile")
    cband_path = cband_dir / f"{site.name}.json"
    cband = json.loads(cband_path.read_text()) if cband_path.exists() else None
    return {
        "site": site.name,
        "biome": site.biome,
        "band": "L (NISAR GUNW)",
        "stack": {key: dataset.attrs.get(key) for key in sorted(dataset.attrs)},
        "interval_days": INTERVAL_DAYS,
        "tau_scale": round(TAU_SCALE, 2),
        "cband_result": str(cband_path) if cband else None,
        "pairs": compare_pairs(samples, midpoints, site_masks(site), cband),
        "caveats": list(CAVEATS),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="understory-lband",
        description="Compare a real NISAR coherence stack with the C-band site results.",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    aoi = sub.add_parser("aoi", help="Write the AOI YAML for a public-coherence site")
    aoi.add_argument("site", choices=sorted(SITES))
    aoi.add_argument("--out", type=Path, required=True)
    check = sub.add_parser("check", help="Compare a built GUNW stack with the C-band result")
    check.add_argument("site", choices=sorted(SITES))
    check.add_argument("--stack", type=Path, required=True, help="Zarr from build-stack")
    check.add_argument("--cband-dir", type=Path, default=Path("results/public-coherence"))
    check.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)

    site = SITES[args.site]
    args.out.parent.mkdir(parents=True, exist_ok=True)
    if args.command == "aoi":
        import yaml

        args.out.write_text(yaml.safe_dump(site_aoi(site), sort_keys=False))
        print(f"wrote {args.out}")
        return 0
    result = check_stack(args.stack, site, args.cband_dir)
    args.out.write_text(json.dumps(result, indent=2) + "\n")
    print(f"wrote {args.out}")
    for pair in result["pairs"]:
        forest = pair["classes"].get("stable-forest", {})
        if "lband" in forest:
            cband = forest.get("cband", {})
            print(
                f"  {pair['midpoint'][:10]} stable forest: L-band median "
                f"{forest['lband']['median']}, C-band {cband.get('median')} "
                f"({pair['season']} 2020), upper bound {cband.get('predicted_lband_upper_bound')}"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
