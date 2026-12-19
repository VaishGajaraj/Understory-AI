"""Real 2020 cloud over the study sites, from Sentinel-2's scene classification.

Sections 4.45 to 4.47 once hid checked labels under simulated cloud; that
was taken out because the cloud was not real. This module reads the real
thing: the scene classification layer (SCL) that ESA's Sen2Cor processor
writes into every Sentinel-2 Level-2A product, as served in Google Cloud's
public copy of the Sentinel-2 archive. It uses the 60 m layer, finer than
the 3-arcsecond (~90 m) coherence cells.

For each site it finds the 100 km MGRS squares that cover the 1-degree
tile, lists every 2020 Level-2A product for them, keeps one product per
acquisition (the 2023 reprocessing, baseline N0500, where it exists), and
counts per coherence cell and month how many acquisitions saw the ground
clear (SCL classes 4, 5 and 6: vegetation, bare ground, water) and how
many saw it at all (any class but 0, no data). Two squares that image the
same cell on the same day count once.
"""

from __future__ import annotations

import json
import logging
import re
import ssl
import urllib.parse
import urllib.request
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import numpy as np

from understory_core.public_coherence import TILE_PX, Site

log = logging.getLogger(__name__)

BUCKET = "gcp-public-data-sentinel-2"
LIST_URL = f"https://storage.googleapis.com/storage/v1/b/{BUCKET}/o"
OBJECT_URL = f"https://storage.googleapis.com/{BUCKET}/"
YEAR = 2020
CLEAR = (4, 5, 6)  # vegetation, not vegetated, water
CACHE = Path("data/scratch/s2-cloud")
SCENE_CACHE = Path("data/scratch/s2-scene")
VEGETATION, NOT_VEGETATED = 4, 5
SOURCE = {
    "name": "Sentinel-2 Level-2A scene classification (SCL, 60 m), 2020",
    "citation": "ESA Copernicus Sentinel-2 data 2020, processed by ESA with Sen2Cor; "
    "Google Cloud public data set gcp-public-data-sentinel-2",
    "license": "Copernicus Sentinel data legal notice (free and open)",
    "url": f"https://storage.googleapis.com/{BUCKET}/L2/tiles",
}

_BANDS = "CDEFGHJKLMNPQRSTUVWX"
_COLUMNS = ("ABCDEFGH", "JKLMNPQR", "STUVWXYZ")
_ROWS = "ABCDEFGHJKLMNPQRSTUV"
_NAME = re.compile(r"/(S2[AB])_MSIL2A_(\d{8}T\d{6})_N(\d{4})_R\d{3}_T(\w{5})_(\d{8}T\d{6})\.SAFE/")


def utm_zones(lat: np.ndarray, lon: np.ndarray) -> np.ndarray:
    """UTM zone numbers, with the grid's exceptions for south-west Norway and Svalbard."""
    zones = np.floor((lon + 180.0) / 6.0).astype(int) + 1
    zones[(lat >= 56) & (lat < 64) & (lon >= 3) & (lon < 12)] = 32
    svalbard = (lat >= 72) & (lat <= 84)
    for lo, hi, zone in ((0, 9, 31), (9, 21, 33), (21, 33, 35), (33, 42, 37)):
        zones[svalbard & (lon >= lo) & (lon < hi)] = zone
    return zones


def mgrs_squares(lat: np.ndarray, lon: np.ndarray) -> list[str]:
    """The MGRS 100 km square names (e.g. ``10TDP``) holding each point."""
    from pyproj import Transformer

    out: list[str] = []
    zones = utm_zones(lat, lon)
    for zone in np.unique(zones):
        for north in (True, False):
            pick = (zones == zone) & ((lat >= 0) if north else (lat < 0))
            if not pick.any():
                continue
            epsg = (32600 if north else 32700) + int(zone)
            east, northing = Transformer.from_crs(4326, epsg, always_xy=True).transform(
                lon[pick], lat[pick]
            )
            for la, e, n in zip(lat[pick], east, northing, strict=True):
                if not -80.0 <= la <= 84.0:
                    raise ValueError(f"latitude {la} is outside the MGRS bands (-80 to 84)")
                # Band X runs 72-84 N, 12 degrees tall: cap the index at the last band.
                band = _BANDS[min(int((la + 80.0) // 8.0), len(_BANDS) - 1)]
                index = int(e // 100_000) - 1
                if index < 0:
                    raise ValueError(f"easting {e:.0f} m is off the zone's 100 km columns")
                col = _COLUMNS[(int(zone) - 1) % 3][index]
                row = _ROWS[(int(n // 100_000) + (5 if zone % 2 == 0 else 0)) % 20]
                out.append(f"{int(zone):02d}{band}{col}{row}")
    return sorted(set(out))


def site_squares(site: Site, step: float = 0.02) -> list[str]:
    """MGRS squares covering a site's 1-degree tile, from a dense grid of points."""
    west, south, east, north = site.bounds
    lats, lons = np.meshgrid(
        np.arange(south + step / 2, north, step), np.arange(west + step / 2, east, step)
    )
    return mgrs_squares(lats.ravel(), lons.ravel())


def _context() -> ssl.SSLContext:
    import os

    bundle = os.environ.get("REQUESTS_CA_BUNDLE") or os.environ.get("CURL_CA_BUNDLE")
    return ssl.create_default_context(cafile=bundle) if bundle else ssl.create_default_context()


def list_scl(square: str, year: int = YEAR) -> list[str]:
    """Object names of one square's 60 m SCL layers for a year, one per acquisition."""
    base = f"L2/tiles/{square[:2]}/{square[2]}/{square[3:]}/"
    names: list[str] = []
    for mission in ("S2A", "S2B"):
        token = ""
        while True:
            query = {
                "prefix": f"{base}{mission}_MSIL2A_{year}",
                "matchGlob": "**/IMG_DATA/R60m/*_SCL_60m.jp2",
                "fields": "items(name),nextPageToken",
                "maxResults": "1000",
            }
            if token:
                query["pageToken"] = token
            url = f"{LIST_URL}?{urllib.parse.urlencode(query)}"
            with urllib.request.urlopen(url, context=_context(), timeout=120) as response:
                page = json.loads(response.read())
            names += [item["name"] for item in page.get("items", [])]
            token = page.get("nextPageToken", "")
            if not token:
                break
    return pick_products(names)


def square_products(square: str, year: int = YEAR) -> tuple[str, list[str]]:
    """A square's SCL products, trying the next latitude band when the archive has none.

    A 100 km square that straddles a latitude band edge is filed under only one
    band's name in the Sentinel-2 tiling grid, not always the band of every point
    inside it.
    """
    names = list_scl(square, year)
    if names:
        return square, names
    band = _BANDS.index(square[2])
    for other in (band + 1, band - 1):
        if 0 <= other < len(_BANDS):
            alt = f"{square[:2]}{_BANDS[other]}{square[3:]}"
            names = list_scl(alt, year)
            if names:
                return alt, names
    return square, []


def pick_products(names: list[str]) -> list[str]:
    """One product per acquisition: the highest processing baseline, then the latest."""
    best: dict[tuple[str, str, str], tuple[str, str, str]] = {}
    for name in names:
        match = _NAME.search(name)
        if match is None:
            continue
        mission, sensed, baseline, tile, made = match.groups()
        key = (mission, sensed, tile)
        if key not in best or (baseline, made) > best[key][:2]:
            best[key] = (baseline, made, name)
    return sorted(v[2] for v in best.values())


def sensing_date(name: str) -> str:
    """The acquisition date (YYYYMMDD) in a product's object name."""
    match = _NAME.search(name)
    if match is None:
        raise ValueError(f"not a Level-2A product name: {name}")
    return match.group(2)[:8]


def read_scl(name: str, site: Site) -> np.ndarray:
    """One SCL layer resampled (nearest) onto a site's coherence grid; 0 where unseen."""
    import rasterio
    from rasterio.crs import CRS
    from rasterio.warp import Resampling, reproject

    from understory_core.public_coherence import gdal_retry_env

    out = np.zeros((TILE_PX, TILE_PX), np.uint8)
    with gdal_retry_env(), rasterio.open(f"/vsicurl/{OBJECT_URL}{name}") as src:
        reproject(
            source=src.read(1),
            destination=out,
            src_transform=src.transform,
            src_crs=src.crs,
            src_nodata=0,
            dst_transform=site.transform,
            dst_crs=CRS.from_epsg(4326),
            dst_nodata=0,
            resampling=Resampling.nearest,
        )
    return out


def add_day(day: np.ndarray, month: int, clear: np.ndarray, seen: np.ndarray) -> None:
    """Add one day's SCL (all squares merged) to the monthly clear and seen counts."""
    clear[month] += np.isin(day, CLEAR).astype(np.uint8)
    seen[month] += (day > 0).astype(np.uint8)


def site_days(
    site: Site,
    counter: dict[str, int] | None = None,
    *,
    year: int = YEAR,
    months: tuple[int, ...] | None = None,
) -> Iterator[tuple[int, np.ndarray]]:
    """Each acquisition day's SCL over a site (all squares merged), with its month (0-11).

    ``months`` (1-12) keeps only acquisitions in those months of ``year``.
    ``counter["listed"]`` counts the products the archive lists (less any in
    ``EXCLUDED_PRODUCTS``, counted in ``counter["excluded"]``) and
    ``counter["used"]`` the ones read. A product that will not open after
    GDAL's retries stops the run, because a count built without it would be
    cached and trusted for good.
    """
    found = dict(square_products(sq, year) for sq in site_squares(site))
    for square, products in found.items():
        log.info("%s: square %s, %d products", site.name, square, len(products))
        if not products:
            raise RuntimeError(f"no {year} Level-2A products for square {square}")
    # Sort by date, then by name: where two squares overlap on one day and both
    # read clear, the later product wins, so the order must not depend on how a
    # set happens to iterate (it changes from run to run).
    names = sorted(
        {n for products in found.values() for n in products},
        key=lambda n: (sensing_date(n), n),
    )
    if months is not None:
        names = [n for n in names if int(sensing_date(n)[4:6]) in months]
    excluded = [n for n in names if n in EXCLUDED_PRODUCTS]
    for name in excluded:
        log.warning("left out %s: %s", name, EXCLUDED_PRODUCTS[name])
    names = [n for n in names if n not in EXCLUDED_PRODUCTS]
    log.info("%s: %d squares, %d products", site.name, len(found), len(names))
    counter = counter if counter is not None else {}
    counter["listed"] = len(names)
    counter["excluded"] = len(excluded)
    counter["used"] = 0
    day = np.zeros((TILE_PX, TILE_PX), np.uint8)
    current = ""
    for name in names:
        date = sensing_date(name)
        if date != current:
            if current:
                yield int(current[4:6]) - 1, day
            current, day = date, np.zeros((TILE_PX, TILE_PX), np.uint8)
        scl = _read_product(name, site)
        counter["used"] += 1
        # Keep a clear reading over a cloudy one where two squares overlap on one day.
        better = (scl > 0) & ((day == 0) | np.isin(scl, CLEAR))
        day[better] = scl[better]
    if current:
        yield int(current[4:6]) - 1, day


class ProductReadError(OSError):
    """A listed product that would not open after GDAL's own retries.

    An OSError, so the plot screener marks only that tile's plots unreadable.
    """


# Products the archive lists that can never be read (a truncated file, say),
# by name, with the reason. They are left out of the count and of ``listed``,
# and the cache records how many were left out. Empty: none found so far.
EXCLUDED_PRODUCTS: dict[str, str] = {}


def _read_product(name: str, site: Site) -> np.ndarray:
    """One product's SCL. An I/O failure stops the run; any other error propagates."""
    from rasterio.errors import RasterioIOError

    try:
        return read_scl(name, site)
    except (RasterioIOError, OSError) as error:
        raise ProductReadError(
            f"{name} would not open ({error}); a count without it would be cached as "
            "complete, so the run stops. If the file is broken for good, add it to "
            "EXCLUDED_PRODUCTS with the reason."
        ) from error


def _check_complete(path: Path, data: Any) -> None:
    """Refuse a cache that holds fewer products than the archive listed when it was built."""
    if "listed" not in data:
        raise ValueError(
            f"{path} does not record how many products were listed; rebuild it "
            "(or stamp it after checking its count against the archive listing)"
        )
    if int(data["products"]) < int(data["listed"]):
        raise ValueError(
            f"{path} holds {int(data['products'])} of {int(data['listed'])} listed products; "
            "delete it and rebuild"
        )


def _save(path: Path, **arrays: Any) -> None:
    """Write a cache file whole or not at all, so a run cut short leaves no broken file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_suffix(".partial.npz")
    np.savez_compressed(partial, **arrays)
    partial.replace(path)


def site_cloud(site: Site, cache: Path = CACHE) -> dict[str, Any]:
    """Monthly clear and seen counts per cell for a site, cached as ``<site>.npz``."""
    path = cache / f"{site.name}.npz"
    if path.exists():
        data = np.load(path)
        _check_complete(path, data)
        return {"clear": data["clear"], "seen": data["seen"], "products": int(data["products"])}
    clear = np.zeros((12, TILE_PX, TILE_PX), np.uint8)
    seen = np.zeros((12, TILE_PX, TILE_PX), np.uint8)
    counter: dict[str, int] = {}
    for month, day in site_days(site, counter):
        add_day(day, month, clear, seen)
    _save(
        path,
        clear=clear,
        seen=seen,
        products=counter["used"],
        listed=counter["listed"],
        excluded=counter["excluded"],
    )
    return {"clear": clear, "seen": seen, "products": counter["used"]}


def add_scene(day: np.ndarray, month: int, vegetated: np.ndarray, bare: np.ndarray) -> None:
    """Add one day's SCL to the monthly counts of vegetation (4) and not-vegetated (5) looks."""
    vegetated[month] += (day == VEGETATION).astype(np.uint8)
    bare[month] += (day == NOT_VEGETATED).astype(np.uint8)


def site_scene(
    site: Site,
    cache: Path = SCENE_CACHE,
    *,
    year: int = YEAR,
    months: tuple[int, ...] | None = None,
) -> dict[str, Any]:
    """Monthly counts of vegetation and not-vegetated looks per cell, cached as ``<site>.npz``.

    Months left out by ``months`` stay at zero; use a separate ``cache`` for
    another year or set of months.
    """
    path = cache / f"{site.name}.npz"
    wanted = np.array(months if months is not None else range(1, 13), dtype=np.int16)
    if path.exists():
        data = np.load(path)
        check_cache(path, data, year, wanted)
        _check_complete(path, data)
        return {
            "vegetated": data["vegetated"],
            "bare": data["bare"],
            "products": int(data["products"]),
        }
    vegetated = np.zeros((12, TILE_PX, TILE_PX), np.uint8)
    bare = np.zeros((12, TILE_PX, TILE_PX), np.uint8)
    counter: dict[str, int] = {}
    for month, day in site_days(site, counter, year=year, months=months):
        add_scene(day, month, vegetated, bare)
    _save(
        path,
        vegetated=vegetated,
        bare=bare,
        products=counter["used"],
        listed=counter["listed"],
        excluded=counter["excluded"],
        year=np.int16(year),
        months=wanted,
    )
    return {"vegetated": vegetated, "bare": bare, "products": counter["used"]}


def check_cache(path: Path, data: Any, year: int, months: np.ndarray) -> None:
    """Refuse a cache built for another year or month set, or one that does not say."""
    if "year" not in data or "months" not in data:
        raise ValueError(f"{path} does not record its year and months; rebuild it")
    if int(data["year"]) != year:
        raise ValueError(f"{path} holds {int(data['year'])}, not {year}; use another cache")
    if not np.array_equal(data["months"], months):
        held = data["months"].tolist()
        raise ValueError(f"{path} holds months {held}, not {months.tolist()}; use another cache")


# The two 2021 caches that later-year checks share: January-June and July-December.
SCENE_2021 = (
    (Path("data/scratch/s2-scene-2021"), (1, 2, 3, 4, 5, 6)),
    (Path("data/scratch/s2-scene-2021-late"), (7, 8, 9, 10, 11, 12)),
)


def site_scene_2021(site: Site) -> dict[str, np.ndarray]:
    """2021 vegetated and not-vegetated look counts per cell, summed over the year."""
    halves = [site_scene(site, cache, year=2021, months=months) for cache, months in SCENE_2021]
    return {
        "bare": np.sum([h["bare"].sum(axis=0, dtype=np.int32) for h in halves], axis=0),
        "vegetated": np.sum([h["vegetated"].sum(axis=0, dtype=np.int32) for h in halves], axis=0),
    }


def visible_both_halves(clear: np.ndarray) -> np.ndarray:
    """Cells with a clear look in January to June and another in July to December."""
    return (clear[:6].sum(axis=0) > 0) & (clear[6:].sum(axis=0) > 0)


def clear_in_every(clear: np.ndarray, months: int) -> np.ndarray:
    """Cells with a clear look in every block of ``months`` months (3: each quarter)."""
    blocks = [clear[i : i + months].sum(axis=0) > 0 for i in range(0, 12, months)]
    return np.logical_and.reduce(blocks)
