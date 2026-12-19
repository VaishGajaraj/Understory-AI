"""Per-polygon coherence evidence: what the stack shows inside a polygon, pair by pair.

A detection or a label is a claim about a place and a time. Reviewing one,
or drawing it for a paper, needs the record behind it: coherence inside the
polygon, coherence of the forest around it, what v1-physics predicted, and
the residual, for every pair, with the pair's geometry and granule. This
module extracts that record for any polygons (labels, detections, or plots
someone hands over) and says where each number came from.

- **Inside**: pixels whose centres fall in the polygon. A polygon smaller
  than a pixel takes the pixel under its centroid and is marked sub-pixel,
  because its signal is diluted by the rest of the cell.
- **Ring**: a band ``ring_px`` wide, ``gap_px`` outside the polygon, minus
  every polygon in the set. Its median is the local reference: weather and
  geometry move inside and ring together; a clearing moves only the inside.
- **Contrast** = ring median - inside median. **z** is the v1-physics
  residual, so it carries the same priors and noise model as detection.
- **Onset**: the first pair where at least half the inside pixels exceed
  ``anomaly_sigma`` and stay there for ``min_pairs`` consecutive pairs, the
  per-pixel rule detection uses, applied to the polygon as a whole.

Evidence is a description, never a verdict: no field here says a clearing
happened.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from datetime import date
from pathlib import Path
from typing import Any

import numpy as np
import shapely
from pydantic import BaseModel, Field
from pyproj import Transformer
from scipy import ndimage
from shapely.geometry import shape
from shapely.geometry.base import BaseGeometry
from shapely.ops import transform
from understory_core.aoi import AreaOfInterest
from understory_core.stack import CoherenceStack

from understory_detect.detectors import V1Config, V1PhysicsDetector, signed_depth


class EvidenceConfig(BaseModel):
    ring_px: int = Field(default=3, ge=1)
    gap_px: int = Field(default=1, ge=0)
    min_pairs: int = Field(default=2, ge=1)
    min_anomalous_fraction: float = Field(default=0.5, gt=0, le=1)
    detector: V1Config = V1Config()


class PairEvidence(BaseModel):
    pair: int
    date: date
    temporal_baseline_days: float | None
    b_perp_m: float | None
    granule_id: str | None
    inside_median: float | None
    inside_iqr: float | None
    ring_median: float | None
    contrast: float | None
    predicted_median: float | None
    # Loss-signed whatever the detector's direction: positive = less coherent
    # than predicted. fraction_anomalous follows the detector's direction.
    z_median: float | None
    fraction_anomalous: float | None


class PolygonEvidence(BaseModel):
    id: str
    properties: dict[str, Any]
    n_pixels: int
    ring_pixels: int
    sub_pixel: bool
    # True when the polygon lies off the stack: its series is empty, not read
    # from the nearest edge pixel of a place the stack never observed.
    outside_stack: bool = False
    onset_pair: int | None
    onset_date: date | None
    series: list[PairEvidence]


class EvidenceReport(BaseModel):
    stack: dict[str, Any]
    polygons_source: dict[str, Any]
    config: dict[str, Any]
    priors_version: str
    environmental_sigma: float
    rule: str
    # Passes at or past the critical baseline: no prediction, so no evidence;
    # the onset rule steps over them rather than restarting its count.
    skipped_passes: list[str] = []
    polygons: list[PolygonEvidence]


def to_stack_crs(geometry: BaseGeometry, stack: CoherenceStack) -> BaseGeometry:
    """Polygons arrive in WGS84 (GeoJSON); a real stack sits in its frame's CRS."""
    crs = stack.crs
    if crs in ("unknown", "EPSG:4326"):
        return geometry
    return transform(Transformer.from_crs("EPSG:4326", crs, always_xy=True).transform, geometry)


def _half_step(axis: np.ndarray) -> float:
    return float(np.abs(np.diff(axis)).min()) / 2 if axis.size > 1 else 0.0


def _covers(axis: np.ndarray, value: float) -> bool:
    """Whether ``value`` falls on the grid: within half a pixel of the outer centres."""
    half = _half_step(axis)
    return bool(axis.min() - half <= value <= axis.max() + half)


def inside_mask(geometry: BaseGeometry, xs: np.ndarray, ys: np.ndarray) -> tuple[np.ndarray, bool]:
    """Pixels whose centres fall inside; the centroid's pixel if none do.

    A polygon that holds no pixel centre and whose centroid is off the grid
    gets an empty mask: it lies outside what the stack observed, and the
    nearest edge pixel says nothing about it.
    """
    grid_x, grid_y = np.meshgrid(xs, ys)
    mask = shapely.contains_xy(geometry, grid_x, grid_y)
    if mask.any():
        return mask, False
    centroid = geometry.centroid
    mask = np.zeros_like(mask)
    if not (_covers(xs, centroid.x) and _covers(ys, centroid.y)):
        return mask, False
    mask[int(np.abs(ys - centroid.y).argmin()), int(np.abs(xs - centroid.x).argmin())] = True
    return mask, True


def _window(
    geometry: BaseGeometry, xs: np.ndarray, ys: np.ndarray, pad_px: int
) -> tuple[slice, slice] | None:
    """The (y, x) index window around a polygon, padded by ``pad_px`` pixels.

    Per-polygon work stays inside this window, so a file of many plots costs
    plots x window, not plots x the whole grid. None when it misses the grid.
    """
    minx, miny, maxx, maxy = geometry.bounds
    pad_x = (pad_px + 1) * 2 * _half_step(xs)
    pad_y = (pad_px + 1) * 2 * _half_step(ys)
    ix = np.flatnonzero((xs >= minx - pad_x) & (xs <= maxx + pad_x))
    iy = np.flatnonzero((ys >= miny - pad_y) & (ys <= maxy + pad_y))
    if not ix.size or not iy.size:
        return None
    return slice(int(iy.min()), int(iy.max()) + 1), slice(int(ix.min()), int(ix.max()) + 1)


def ring_mask(inside: np.ndarray, exclude: np.ndarray, ring_px: int, gap_px: int) -> np.ndarray:
    square = np.ones((3, 3), dtype=bool)
    near = np.asarray(
        ndimage.binary_dilation(inside, square, iterations=gap_px) if gap_px else inside, bool
    )
    outer = np.asarray(ndimage.binary_dilation(inside, square, iterations=gap_px + ring_px), bool)
    return outer & ~near & ~exclude


def _median(values: np.ndarray) -> float | None:
    values = values[np.isfinite(values)]
    return round(float(np.median(values)), 4) if values.size else None


def _iqr(values: np.ndarray) -> float | None:
    values = values[np.isfinite(values)]
    if not values.size:
        return None
    q25, q75 = np.quantile(values, [0.25, 0.75])
    return round(float(q75 - q25), 4)


def onset(fractions: list[float | None], min_fraction: float, min_pairs: int) -> int | None:
    run = 0
    for t, fraction in enumerate(fractions):
        run = run + 1 if fraction is not None and fraction >= min_fraction else 0
        if run == min_pairs:
            return t - min_pairs + 1
    return None


def _pair_records(stack: CoherenceStack) -> list[dict[str, Any]]:
    raw = stack.dataset.attrs.get("pair_geometry")
    records = json.loads(raw) if isinstance(raw, str) else (raw or [])
    n_pairs = stack.coherence.sizes["time"]
    return records if len(records) == n_pairs else [{} for _ in range(n_pairs)]


def _feature_id(feature: dict[str, Any], index: int) -> str:
    """The plot's own id (0 is an id too), else the feature's, else a position."""
    props = feature.get("properties") or {}
    for candidate in (props.get("id"), feature.get("id")):
        if candidate is not None and str(candidate) != "":
            return str(candidate)
    return f"polygon-{index:04d}"


def extract_evidence(
    stack: CoherenceStack, features: list[dict[str, Any]], config: EvidenceConfig | None = None
) -> EvidenceReport:
    config = config or EvidenceConfig()
    detector = V1PhysicsDetector(config.detector)
    parts = detector.residual(stack, keep_predicted=True)
    coherence = stack.coherence.load().values
    z, predicted = parts["z"].values, parts["predicted"].values
    # The same per-pixel rule detection uses: depth in the detector's
    # direction, so a gain detector's evidence counts gains.
    depth = signed_depth(parts["z"], config.detector.direction).values
    skipped = list(parts["z"].attrs.get("skipped_passes", []))
    xs, ys = stack.coherence["x"].values, stack.coherence["y"].values
    valid = np.asarray(stack.valid.values, bool) if stack.valid is not None else None
    if valid is not None and valid.ndim == 3:
        valid = valid[0]
    dates = [np.datetime64(t, "D").astype(date) for t in stack.coherence["time"].values]
    pairs = _pair_records(stack)
    sigma = config.detector.baseline.anomaly_sigma
    pad = config.gap_px + config.ring_px + 1

    geometries = [to_stack_crs(shape(f["geometry"]), stack) for f in features]
    located: list[tuple[tuple[slice, slice] | None, np.ndarray, bool]] = []
    every_polygon = np.zeros((ys.size, xs.size), dtype=bool)
    for geometry in geometries:
        window = _window(geometry, xs, ys, pad)
        if window is None:
            located.append((None, np.zeros((0, 0), bool), False))
            continue
        local, sub_pixel = inside_mask(geometry, xs[window[1]], ys[window[0]])
        every_polygon[window] |= local
        located.append((window, local, sub_pixel))

    out = []
    for index, (feature, (window, local, sub_pixel)) in enumerate(
        zip(features, located, strict=True)
    ):
        outside = window is None or not local.any()
        if window is None:
            window = (slice(0, 0), slice(0, 0))
        inside = local & valid[window] if valid is not None else local
        ring = ring_mask(inside, every_polygon[window], config.ring_px, config.gap_px)
        if valid is not None:
            ring &= valid[window]
        series = []
        for t in range(coherence.shape[0]):
            values = coherence[t][window]
            inside_values, ring_values = values[inside], values[ring]
            inside_z = z[t][window][inside]
            inside_depth = depth[t][window][inside]
            scored = inside_depth[np.isfinite(inside_depth)]
            inside_median, ring_median = _median(inside_values), _median(ring_values)
            record = pairs[t]
            series.append(
                PairEvidence(
                    pair=t,
                    date=dates[t],
                    temporal_baseline_days=record.get("temporal_baseline_days"),
                    b_perp_m=record.get("b_perp_mid_m"),
                    granule_id=record.get("granule_id"),
                    inside_median=inside_median,
                    inside_iqr=_iqr(inside_values),
                    ring_median=ring_median,
                    contrast=(
                        round(ring_median - inside_median, 4)
                        if inside_median is not None and ring_median is not None
                        else None
                    ),
                    predicted_median=_median(predicted[t][window][inside]),
                    z_median=_median(inside_z),
                    fraction_anomalous=(
                        round(float((scored > sigma).mean()), 4) if scored.size else None
                    ),
                )
            )
        scorable = [t for t, d in enumerate(dates) if d.isoformat() not in skipped]
        found = onset(
            [series[t].fraction_anomalous for t in scorable],
            config.min_anomalous_fraction,
            config.min_pairs,
        )
        start = scorable[found] if found is not None else None
        out.append(
            PolygonEvidence(
                id=_feature_id(feature, index),
                properties=feature.get("properties") or {},
                n_pixels=int(inside.sum()),
                ring_pixels=int(ring.sum()),
                sub_pixel=sub_pixel,
                outside_stack=outside,
                onset_pair=start,
                onset_date=dates[start] if start is not None else None,
                series=series,
            )
        )

    attrs = stack.dataset.attrs
    return EvidenceReport(
        stack={
            "aoi": stack.aoi.name,
            "crs": stack.crs,
            "pairs": len(dates),
            "first_pair": dates[0] if dates else None,
            "last_pair": dates[-1] if dates else None,
            "looks_effective": attrs.get("looks_effective"),
            "title": attrs.get("title"),
            "generator": attrs.get("generator"),
        },
        polygons_source={},
        config=config.model_dump(mode="json"),
        priors_version=detector.priors.version,
        environmental_sigma=detector.environmental_sigma,
        skipped_passes=skipped,
        rule=(
            f"onset = first of {config.min_pairs} consecutive pairs with at least "
            f"{config.min_anomalous_fraction:.0%} of inside pixels above {sigma:g} sigma "
            f"({config.detector.direction} direction)"
        ),
        polygons=out,
    )


def read_features(path: Path) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Polygon features from a GeoJSON file, with the file's provenance."""
    raw = path.read_bytes()
    data = json.loads(raw)
    if data.get("type") == "FeatureCollection":
        features = data["features"]
    elif data.get("type") in ("Polygon", "MultiPolygon"):
        # A bare geometry is one plot, not an empty file.
        features = [{"type": "Feature", "properties": {}, "geometry": data}]
    else:
        features = [data]
    polygons = [
        f for f in features if (f.get("geometry") or {}).get("type") in ("Polygon", "MultiPolygon")
    ]
    source = {
        "file": path.name,
        "sha256": hashlib.sha256(raw).hexdigest(),
        "features": len(features),
        "polygons": len(polygons),
    }
    return polygons, source


CSV_COLUMNS = [
    "polygon_id",
    "outside_stack",
    "n_pixels",
    "pair",
    "date",
    "temporal_baseline_days",
    "b_perp_m",
    "granule_id",
    "inside_median",
    "inside_iqr",
    "ring_median",
    "contrast",
    "predicted_median",
    "z_median",
    "fraction_anomalous",
]


def to_rows(report: EvidenceReport) -> list[dict[str, Any]]:
    """Long format, one row per polygon and pair: what figure scripts read."""
    rows = []
    for polygon in report.polygons:
        for pair in polygon.series:
            rows.append(
                {
                    "polygon_id": polygon.id,
                    "outside_stack": polygon.outside_stack,
                    "n_pixels": polygon.n_pixels,
                    **pair.model_dump(mode="json"),
                }
            )
    return rows


def main(argv: list[str] | None = None) -> int:
    """``understory-evidence``: per-polygon coherence evidence from a stack.

    understory-evidence STACK.zarr --aoi AOI.yaml --polygons labels.geojson \\
        --out evidence.json [--csv evidence.csv] [--priors priors/x.yaml]
    """
    parser = argparse.ArgumentParser(prog="understory-evidence", description=main.__doc__)
    parser.add_argument("stack", type=Path)
    parser.add_argument("--aoi", type=Path, required=True)
    parser.add_argument("--polygons", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--csv", type=Path)
    parser.add_argument("--priors", type=Path)
    parser.add_argument("--looks", type=float, help="only for stacks without measured looks")
    parser.add_argument("--class", dest="land_cover_class", default="tree-cover")
    parser.add_argument("--ring-px", type=int, default=3)
    parser.add_argument(
        "--direction",
        choices=("loss", "gain", "both"),
        default="loss",
        help="which change counts as anomalous (default: loss of coherence)",
    )
    args = parser.parse_args(argv)

    stack = CoherenceStack.open(args.stack, AreaOfInterest.from_yaml(args.aoi))
    features, source = read_features(args.polygons)
    config = EvidenceConfig(
        ring_px=args.ring_px,
        detector=V1Config(
            priors=str(args.priors) if args.priors else None,
            looks_effective=args.looks,
            land_cover_class=args.land_cover_class,
            direction=args.direction,
        ),
    )
    report = extract_evidence(stack, features, config).model_copy(
        update={"polygons_source": source}
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(report.model_dump_json(indent=2) + "\n")
    if args.csv:
        with args.csv.open("w", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=CSV_COLUMNS)
            writer.writeheader()
            writer.writerows(to_rows(report))
    with_onset = sum(p.onset_pair is not None for p in report.polygons)
    outside = sum(p.outside_stack for p in report.polygons)
    print(
        f"{len(report.polygons)} polygons over {report.stack['pairs']} pairs; "
        f"{with_onset} with an onset under {report.priors_version}; "
        f"{outside} outside the stack (not observed); wrote {args.out}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
