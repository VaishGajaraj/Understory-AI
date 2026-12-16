"""Write synthetic OPERA DIST-ALERT layer files for tests and CI benchmarks.

The files follow the real product's naming, layer split, dtypes, nodata
values and date epoch, so the reader is exercised exactly as on downloaded
granules. They are fixtures: generated, never observed.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

import numpy as np
from pyproj import Transformer
from shapely.geometry import box, mapping, shape
from shapely.ops import transform as shapely_transform
from understory_core.opera_dist import DATE_EPOCH, DATE_NODATA, LAYERS, Product


@dataclass(frozen=True)
class FixtureAlert:
    geometry: dict  # GeoJSON, EPSG:4326
    first_date: date
    status: int  # a DIST-ALERT status code


def granule_stem(product: Product, tile: str, acquired: datetime) -> str:
    stamp = acquired.strftime("%Y%m%dT%H%M%SZ")
    sensor = "S1A" if product == "S1" else "S2A"
    return f"OPERA_L3_DIST-ALERT-{product}_T{tile}_{stamp}_{stamp}_{sensor}_30_v1.0"


def write_dist_granule(
    directory: Path,
    *,
    product: Product,
    tile: str,
    acquired: datetime,
    crs: str,
    bounds_wgs84: tuple[float, float, float, float],
    alerts: list[FixtureAlert],
    pixel_m: float = 30.0,
) -> tuple[Path, Path]:
    """Write one granule's STATUS and DATE layers covering ``bounds_wgs84``."""
    import rasterio
    from rasterio.features import rasterize
    from rasterio.transform import from_origin

    to_utm = Transformer.from_crs("EPSG:4326", crs, always_xy=True).transform
    footprint = shapely_transform(to_utm, box(*bounds_wgs84))
    minx, miny, maxx, maxy = footprint.bounds
    width = int(np.ceil((maxx - minx) / pixel_m))
    height = int(np.ceil((maxy - miny) / pixel_m))
    transform = from_origin(minx, maxy, pixel_m, pixel_m)

    status = np.zeros((height, width), dtype=np.uint8)
    days = np.full((height, width), DATE_NODATA, dtype=np.int16)
    for alert in alerts:
        geom = mapping(shapely_transform(to_utm, shape(alert.geometry)))
        burned = rasterize([(geom, 1)], out_shape=status.shape, transform=transform) == 1
        status[burned] = alert.status
        days[burned] = (alert.first_date - DATE_EPOCH).days

    directory.mkdir(parents=True, exist_ok=True)
    stem = granule_stem(product, tile, acquired)
    status_layer, date_layer = LAYERS[product]
    paths = []
    for layer, values, nodata in (
        (status_layer, status, 255),
        (date_layer, days, DATE_NODATA),
    ):
        path = directory / f"{stem}_{layer}.tif"
        with rasterio.open(
            path,
            "w",
            driver="GTiff",
            width=width,
            height=height,
            count=1,
            dtype=values.dtype,
            crs=crs,
            transform=transform,
            nodata=nodata,
        ) as dst:
            dst.write(values, 1)
        paths.append(path)
    return paths[0], paths[1]
