"""Read OPERA DIST-ALERT status and date layers into alert polygons.

OPERA publishes two near-real-time disturbance alert products on the same
30 m MGRS tiling: **DIST-ALERT-HLS** (optical, Harmonized Landsat Sentinel-2,
vegetation-cover loss) and **DIST-ALERT-S1** (C-band backscatter change,
operational since October 2026). Both ship one GeoTIFF per layer, share the
status vocabulary below, and count disturbance dates in days since
2020-12-31. Understory uses them two ways, from this one reader:

- the HLS product becomes *label records*, an independent institutional
  record in the sense of the label library's evidence standard (optical, so it
  bounds recall from below exactly as DETER does);
- the S1 product is *replayed as a detector* through the benchmark harness, so
  the operational C-band alert is scored on the same labels, tolerances and
  lead metric as the L-band detectors.

The status table is copied from the producer's source
(``opera-adt/dist-s1``, ``src/dist_s1/constants.py``, product version 1.0).
The HLS ``VEG-DIST-STATUS`` layer uses the same nine codes. Any value outside
the table raises: a silent remap after a product revision would turn every
downstream number into fiction.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Literal

import numpy as np
from pydantic import BaseModel, Field
from pyproj import Transformer
from shapely.geometry import mapping, shape
from shapely.geometry.base import BaseGeometry
from shapely.ops import transform as shapely_transform
from shapely.ops import unary_union

logger = logging.getLogger(__name__)

DATE_EPOCH = date(2020, 12, 31)
STATUS_NODATA = 255
DATE_NODATA = -1

Product = Literal["S1", "HLS"]
Confidence = Literal["low", "high"]
Stage = Literal["first", "provisional", "confirmed", "finished"]

# code -> (stage, confidence). 0 is "no disturbance", 255 is no data.
STATUS_CODES: dict[int, tuple[Stage, Confidence]] = {
    1: ("first", "low"),
    2: ("provisional", "low"),
    3: ("confirmed", "low"),
    4: ("first", "high"),
    5: ("provisional", "high"),
    6: ("confirmed", "high"),
    7: ("finished", "low"),
    8: ("finished", "high"),
}
_KNOWN_VALUES = frozenset({0, STATUS_NODATA, *STATUS_CODES})

# How many independent detections each stage represents (producer docs:
# provisional = 2 in the confirmation window, confirmed = at least 3).
STAGE_DETECTIONS: dict[Stage, int] = {"first": 1, "provisional": 2, "confirmed": 3, "finished": 3}
_STAGE_RANK: dict[Stage, int] = {"first": 0, "provisional": 1, "confirmed": 2, "finished": 2}

LAYERS: dict[Product, tuple[str, str]] = {
    "S1": ("GEN-DIST-STATUS", "GEN-DIST-DATE"),
    "HLS": ("VEG-DIST-STATUS", "VEG-DIST-DATE"),
}

_NAME = re.compile(
    r"OPERA_L3_DIST-ALERT-(?P<product>S1|HLS)_T(?P<tile>\d{2}[A-Z]{3})_"
    r"(?P<acquired>\d{8}T\d{6}Z)_(?P<processed>\d{8}T\d{6}Z)_.*?"
    r"(?P<layer>(?:GEN|VEG)-[A-Z-]+?)\.tif$"
)


@dataclass(frozen=True)
class GranuleName:
    product: Product
    tile: str
    acquired: datetime
    layer: str


def parse_granule_name(path: str | Path) -> GranuleName:
    """Product, MGRS tile, acquisition time and layer from an OPERA file name."""
    name = Path(path).name
    match = _NAME.search(name)
    if not match:
        raise ValueError(f"{name}: not an OPERA DIST-ALERT layer file name")
    return GranuleName(
        product=match["product"],  # type: ignore[arg-type]
        tile=match["tile"],
        acquired=datetime.strptime(match["acquired"], "%Y%m%dT%H%M%SZ"),
        layer=match["layer"],
    )


class AlertPolicy(BaseModel):
    """Which pixels count as an alert. Defaults follow GFW practice of
    surfacing high-confidence alerts once they are at least provisional."""

    min_confidence: Confidence = "high"
    min_stage: Literal["first", "provisional", "confirmed"] = "provisional"
    include_finished: bool = True
    # Pixels whose disturbance dates differ by more than this are separate
    # events even when adjacent: two clearings a season apart are two events.
    date_gap_days: int = Field(default=30, ge=1)
    min_area_ha: float = Field(default=0.5, ge=0)
    # An alert polygon takes the most advanced stage (and high confidence) only
    # when at least this share of its pixels reach it, so a few confirmed
    # pixels cannot promote a polygon of first detections.
    status_share: float = Field(default=0.5, gt=0, le=1)


@dataclass(frozen=True)
class DistRaster:
    """One tile's status and date layers on their native UTM grid."""

    product: Product
    tile: str
    acquired: datetime
    status: np.ndarray  # uint8
    days: np.ndarray  # int16 days since DATE_EPOCH, -1 nodata
    transform: object  # affine.Affine
    crs: str

    @property
    def pixel_area_ha(self) -> float:
        a = self.transform
        return abs(a.a * a.e - a.b * a.d) / 10_000.0  # type: ignore[attr-defined]


def check_status_values(status: np.ndarray, source: str) -> None:
    unknown = sorted(set(np.unique(status).tolist()) - _KNOWN_VALUES)
    if unknown:
        raise ValueError(
            f"{source}: status values {unknown} are not in the DIST-ALERT table "
            "(product revision?) — update STATUS_CODES from the producer's source"
        )


def read_dist_raster(status_path: Path, date_path: Path) -> DistRaster:
    """Read one tile's status and date layers; both must share a grid."""
    import rasterio

    status_name = parse_granule_name(status_path)
    date_name = parse_granule_name(date_path)
    if (status_name.product, status_name.tile, status_name.acquired) != (
        date_name.product,
        date_name.tile,
        date_name.acquired,
    ):
        raise ValueError(f"{status_path.name} and {date_path.name} are not the same granule")
    expected = LAYERS[status_name.product]
    if (status_name.layer, date_name.layer) != expected:
        raise ValueError(
            f"expected layers {expected} for DIST-ALERT-{status_name.product}, got "
            f"{(status_name.layer, date_name.layer)}"
        )
    with rasterio.open(status_path) as s, rasterio.open(date_path) as d:
        if s.transform != d.transform or s.crs != d.crs or s.shape != d.shape:
            raise ValueError(f"{status_path.name}: status and date layers are on different grids")
        status = s.read(1)
        days = d.read(1).astype(np.int16)
        transform, crs = s.transform, s.crs.to_string()
    check_status_values(status, status_path.name)
    return DistRaster(
        product=status_name.product,
        tile=status_name.tile,
        acquired=status_name.acquired,
        status=status,
        days=days,
        transform=transform,
        crs=crs,
    )


def alert_mask(status: np.ndarray, policy: AlertPolicy) -> np.ndarray:
    """Boolean mask of pixels the policy counts as alerts."""
    mask = np.zeros(status.shape, dtype=bool)
    floor = _STAGE_RANK[policy.min_stage]
    for code, (stage, confidence) in STATUS_CODES.items():
        if policy.min_confidence == "high" and confidence != "high":
            continue
        if stage == "finished" and not policy.include_finished:
            continue
        if _STAGE_RANK[stage] >= floor:
            mask |= status == code
    return mask


class AlertPolygon(BaseModel):
    """One spatially connected, temporally coherent group of alert pixels."""

    product: Product
    tile: str
    granule_acquired: datetime
    geometry: dict = Field(description="GeoJSON Polygon/MultiPolygon, EPSG:4326")
    first_date: date
    last_date: date
    area_ha: float
    n_pixels: int
    stage: Stage
    confidence: Confidence

    model_config = {"frozen": True}


def days_to_date(days: int) -> date:
    return DATE_EPOCH + timedelta(days=int(days))


def _date_groups(values: np.ndarray, gap: int) -> list[tuple[int, int]]:
    """Split sorted unique day values into runs with no internal gap > gap."""
    uniq = np.unique(values)
    groups: list[tuple[int, int]] = []
    start = prev = int(uniq[0])
    for v in uniq[1:]:
        v = int(v)
        if v - prev > gap:
            groups.append((start, prev))
            start = v
        prev = v
    groups.append((start, prev))
    return groups


def alert_polygons(
    raster: DistRaster,
    policy: AlertPolicy,
    *,
    clip_to: BaseGeometry | None = None,
    window: tuple[date, date] | None = None,
) -> list[AlertPolygon]:
    """Vectorize alerts: connected components split by disturbance date.

    ``clip_to`` is an EPSG:4326 geometry (the AOI); ``window`` keeps only
    pixels whose disturbance date falls inside it (inclusive).
    """
    from rasterio import features
    from scipy import ndimage

    mask = alert_mask(raster.status, policy) & (raster.days != DATE_NODATA)
    if window is not None:
        lo = (window[0] - DATE_EPOCH).days
        hi = (window[1] - DATE_EPOCH).days
        mask &= (raster.days >= lo) & (raster.days <= hi)
    if not mask.any():
        return []

    to_wgs84 = Transformer.from_crs(raster.crs, "EPSG:4326", always_xy=True).transform
    # Pixels whose centres fall inside the AOI: a clipped alert's stage is voted
    # by what lies inside, as its area and pixel count are.
    inside: np.ndarray | None = None
    if clip_to is not None:
        to_native = Transformer.from_crs("EPSG:4326", raster.crs, always_xy=True).transform
        inside = features.geometry_mask(
            [mapping(shapely_transform(to_native, clip_to))],
            out_shape=mask.shape,
            transform=raster.transform,  # type: ignore[arg-type]
            invert=True,
        )
    labeled = ndimage.label(mask, structure=np.ones((3, 3), dtype=bool))
    labels, n = np.asarray(labeled[0]), int(labeled[1])  # type: ignore[index]
    out: list[AlertPolygon] = []
    for component in range(1, n + 1):
        in_component = labels == component
        for lo_day, hi_day in _date_groups(raster.days[in_component], policy.date_gap_days):
            pixels = in_component & (raster.days >= lo_day) & (raster.days <= hi_day)
            n_pixels = int(pixels.sum())
            area_ha = n_pixels * raster.pixel_area_ha
            if area_ha < policy.min_area_ha:
                continue
            shapes: Iterable[tuple[dict, float]] = features.shapes(  # type: ignore[assignment]
                pixels.astype(np.uint8),
                mask=pixels,
                transform=raster.transform,  # type: ignore[arg-type]
            )
            pieces = [shape(geom) for geom, value in shapes if value == 1]
            geometry = shapely_transform(to_wgs84, unary_union(pieces))
            if clip_to is not None:
                if not geometry.intersects(clip_to):
                    continue
                # Only area is an alert: an edge touch clips to a line or point.
                clipped = _polygon_part(geometry.intersection(clip_to))
                if clipped is None:
                    continue
                # Area and pixel count describe what lies inside the AOI.
                kept = clipped.area / geometry.area
                area_ha *= kept
                if area_ha < policy.min_area_ha:
                    continue
                n_pixels = max(1, round(n_pixels * kept))
                geometry = clipped
            voters = pixels & inside if inside is not None and (pixels & inside).any() else pixels
            stage, confidence = _dominant_status(raster.status[voters], policy.status_share)
            out.append(
                AlertPolygon(
                    product=raster.product,
                    tile=raster.tile,
                    granule_acquired=raster.acquired,
                    geometry=mapping(geometry),
                    first_date=days_to_date(lo_day),
                    last_date=days_to_date(hi_day),
                    area_ha=round(area_ha, 4),
                    n_pixels=n_pixels,
                    stage=stage,
                    confidence=confidence,
                )
            )
    return out


def _stage_order(stage: Stage) -> tuple[int, bool]:
    return (_STAGE_RANK[stage], stage == "finished")


def _dominant_status(codes: np.ndarray, share: float = 0.5) -> tuple[Stage, Confidence]:
    """The stage and confidence that at least ``share`` of the polygon's pixels reach.

    The most advanced stage such that that share of the pixels are at it or
    beyond, so a few confirmed pixels cannot make a mostly first-detection
    polygon confirmed; high confidence likewise needs that share.
    """
    counts = np.bincount(codes.ravel().astype(np.int64), minlength=max(STATUS_CODES) + 1)
    by_code = {code: int(counts[code]) for code in STATUS_CODES if counts[code]}
    total = sum(by_code.values())
    if total == 0:
        raise ValueError("alert polygon has no known status codes")
    need = share * total
    stages: list[Stage] = sorted(
        {STATUS_CODES[c][0] for c in by_code}, key=_stage_order, reverse=True
    )
    stage: Stage = stages[-1]
    for candidate in stages:
        at_or_beyond = sum(
            n
            for c, n in by_code.items()
            if _stage_order(STATUS_CODES[c][0]) >= _stage_order(candidate)
        )
        if at_or_beyond >= need:
            stage = candidate
            break
    high = sum(n for c, n in by_code.items() if STATUS_CODES[c][1] == "high")
    confidence: Confidence = "high" if high >= need else "low"
    return stage, confidence


def _polygon_part(geometry: BaseGeometry) -> BaseGeometry | None:
    """The polygonal part of a clip result, or None when nothing with area is left."""
    if geometry.is_empty:
        return None
    if geometry.geom_type in ("Polygon", "MultiPolygon"):
        return geometry if geometry.area > 0 else None
    if geometry.geom_type == "GeometryCollection":
        parts = [
            g for g in getattr(geometry, "geoms", []) if g.geom_type in ("Polygon", "MultiPolygon")
        ]
        merged = unary_union(parts) if parts else None
        return merged if merged is not None and merged.area > 0 else None
    return None


def merge_across_tiles(polygons: list[AlertPolygon], date_gap_days: int) -> list[AlertPolygon]:
    """Merge the same alert seen on two overlapping MGRS tiles.

    Adjacent MGRS tiles overlap, so one clearing near a tile edge is published
    twice. Polygons from *different* tiles that intersect and whose date ranges
    lie within ``date_gap_days`` of each other become one; polygons on the same
    tile are already separate events by construction and are left alone.
    """
    merged: list[AlertPolygon] = []
    for poly in sorted(polygons, key=lambda p: (p.first_date, p.tile)):
        geom = shape(poly.geometry)
        for i, existing in enumerate(merged):
            if existing.tile == poly.tile or poly.tile in existing.tile.split("+"):
                continue
            close = (poly.first_date - existing.last_date).days <= date_gap_days and (
                existing.first_date - poly.last_date
            ).days <= date_gap_days
            if close and shape(existing.geometry).intersects(geom):
                union = unary_union([shape(existing.geometry), geom])
                stage = max((existing.stage, poly.stage), key=_stage_order)
                merged[i] = existing.model_copy(
                    update={
                        "tile": f"{existing.tile}+{poly.tile}",
                        "geometry": mapping(union),
                        "first_date": min(existing.first_date, poly.first_date),
                        "last_date": max(existing.last_date, poly.last_date),
                        "area_ha": max(existing.area_ha, poly.area_ha),
                        "n_pixels": max(existing.n_pixels, poly.n_pixels),
                        "stage": stage,
                        "confidence": "high"
                        if "high" in (existing.confidence, poly.confidence)
                        else "low",
                    }
                )
                break
        else:
            merged.append(poly)
    return merged


# --- Catalog search (NASA CMR) ---------------------------------------------
# Defaults for the two collections. The HLS name is LP DAAC's published one;
# the S1 name follows the same convention and is confirmed at run time by
# ``scripts/fetch_opera_dist.py``, which falls back to a keyword search and
# prints what the catalog actually calls it when a short name returns nothing.
CMR_SHORT_NAMES: dict[Product, str] = {
    "S1": "OPERA_L3_DIST-ALERT-S1_V1",
    "HLS": "OPERA_L3_DIST-ALERT-HLS_V1",
}
CMR_GRANULES_URL = "https://cmr.earthdata.nasa.gov/search/granules.json"
CMR_COLLECTIONS_URL = "https://cmr.earthdata.nasa.gov/search/collections.json"


def layer_urls(entry: dict, product: Product) -> dict[str, str]:
    """HTTPS download links for the STATUS and DATE layers of one CMR entry.

    Only ``https`` data links count: CMR entries also list s3:// links for
    in-region access and browse images that share the layer names.
    """
    wanted = LAYERS[product]
    found: dict[str, str] = {}
    for link in entry.get("links", []):
        href = str(link.get("href", ""))
        if not href.startswith("https://") or not str(link.get("rel", "")).endswith("/data#"):
            continue
        for layer in wanted:
            if href.endswith(f"_{layer}.tif"):
                found[layer] = href
    return found


def latest_per_tile(entries: list[dict], product: Product) -> list[tuple[GranuleName, dict]]:
    """The newest catalog entry for each MGRS tile that has both layers."""
    latest: dict[str, tuple[GranuleName, dict]] = {}
    for entry in entries:
        urls = layer_urls(entry, product)
        if len(urls) != 2:
            continue
        name = parse_granule_name(urls[LAYERS[product][0]])
        if name.tile not in latest or name.acquired > latest[name.tile][0].acquired:
            latest[name.tile] = (name, urls)
    return [latest[t] for t in sorted(latest)]
