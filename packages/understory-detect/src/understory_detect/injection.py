"""Implant known clearings into a coherence stack and measure what is found.

Synthetic size sweeps (``scripts/size_sweep.py``) test a detector against
noise the generator invented. Injection tests it against the noise a real
stack actually has: its weather, its speckle, its geometry, its seasonal
cycle. A clearing of known size, shape, sub-pixel fill and onset is written
into a copy of the stack; every registered detector runs on it; whether each
implant was found, and when, is recorded. The output is a detection
probability per implant class, the smallest area detected reliably, and a
threshold sweep pairing implant recall with the background detection rate on
the untouched stack.

**What an implant does to a pixel.** A fraction ``fill`` of the cell is
cleared. The cleared part decorrelates fully on the pair spanning the event.
Afterwards it either stays decorrelated (``persistent``: continued
disturbance, slash, regrowth) or becomes coherent bare ground
(``drop-recover``: a clean clear-cut, which at L-band is *more* coherent than
the forest it replaced). The two parts mix in proportion to their backscatter
power, and bare ground returns much less power than a forest canopy at
L-band, so the cleared part's weight is ``fill * r / (fill * r + 1 - fill)``
with ``r`` the cleared/forest power ratio. That weighting is why a 50% clear
pixel moves coherence far less than half way.

**Noise.** With known effective looks the mixed pixel is re-sampled through
the complex-look estimator (``synthetic.estimate_coherence``), taking the
observed coherence as the forest term; otherwise the observed value is shifted
by the expected change, which keeps the stack's own noise exactly but
understates spread inside the cleared part.

**Real events.** On a real stack the detector also finds real disturbances.
Implants are placed away from everything the detector finds on the untouched
stack, and detections present in that baseline run are excluded before
matching, so a real event cannot be credited to an implant.

This is characterization, bounded by the eval-mirror caveat (RESEARCH.md
section 7): implants follow the same physical model the v1 statistic assumes,
so injection recall is an upper bound on what the model-matched detector will
do on real clearings that break the model.
"""

from __future__ import annotations

import itertools
import logging
from dataclasses import dataclass
from datetime import date
from typing import Literal

import numpy as np
import xarray as xr
from pydantic import BaseModel, Field
from pyproj import Transformer
from shapely.geometry import box, mapping, shape
from understory_core.geodesy import pixel_area_ha
from understory_core.stack import CoherenceStack
from understory_labels.events import DisturbanceEvent

from understory_detect.interface import Detection
from understory_detect.scoring import MatchingTolerances, match_detections
from understory_detect.synthetic import estimate_coherence

logger = logging.getLogger(__name__)

Recovery = Literal["persistent", "drop-recover"]


class ImplantGrid(BaseModel):
    """Every combination of these is implanted ``replicates`` times."""

    shapes: list[Literal["blob", "line"]] = ["blob", "line"]
    lengths_px: list[int] = Field(default=[3, 4, 6, 8, 12], min_length=1)
    widths_px: list[int] = Field(default=[1, 2], min_length=1)
    fills: list[float] = Field(default=[1.0, 0.5, 0.25], min_length=1)
    recovery: list[Recovery] = ["persistent", "drop-recover"]
    replicates: int = Field(default=3, ge=1)
    # Coherence of the cleared fraction after the event.
    post_coherence: float = Field(default=0.05, ge=0, le=1)
    bare_coherence: float = Field(default=0.7, ge=0, le=1)
    # Cleared-to-forest backscatter power ratio (about -7 dB at L-band).
    power_ratio: float = Field(default=0.2, gt=0, le=1)
    method: Literal["auto", "resimulate", "shift"] = "auto"


@dataclass(frozen=True)
class Implant:
    id: str
    shape: Literal["blob", "line"]
    length_px: int
    width_px: int
    fill: float
    recovery: Recovery
    onset: int  # index of the first pair spanning the event
    rows: np.ndarray
    cols: np.ndarray

    @property
    def n_pixels(self) -> int:
        return len(self.rows)


def expand_grid(grid: ImplantGrid) -> list[dict]:
    """One dict per implant to place: the grid's combinations x replicates.

    Blobs ignore width (a blob is length x length), so their width variants
    collapse to one.
    """
    specs: list[dict] = []
    for shape_, length, width, fill, recovery in itertools.product(
        grid.shapes, grid.lengths_px, grid.widths_px, grid.fills, grid.recovery
    ):
        if shape_ == "blob" and width != grid.widths_px[0]:
            continue
        for replicate in range(grid.replicates):
            specs.append(
                {
                    "shape": shape_,
                    "length_px": length,
                    "width_px": length if shape_ == "blob" else width,
                    "fill": fill,
                    "recovery": recovery,
                    "replicate": replicate,
                }
            )
    return specs


def cleared_weight(fill: float, power_ratio: float) -> float:
    """Share of the mixed pixel's coherence carried by the cleared part."""
    cleared = fill * power_ratio
    return cleared / (cleared + (1.0 - fill))


def place_implants(
    specs: list[dict],
    shape_yx: tuple[int, int],
    onsets: tuple[int, int],
    spacing_px: int,
    rng: np.random.Generator,
    exclude: np.ndarray | None = None,
    valid: np.ndarray | None = None,
) -> tuple[list[Implant], list[dict]]:
    """Place as many specs as fit one per ``spacing_px`` cell; return the rest.

    Cells touching ``exclude`` (dilated by one cell) or with invalid pixels are
    skipped. Onsets cycle through the allowed range so no single pass carries
    enough implanted pixels to trip a scene-wide guard.
    """
    n_y, n_x = shape_yx
    cells = [
        (y0, x0)
        for y0 in range(0, n_y - spacing_px + 1, spacing_px)
        for x0 in range(0, n_x - spacing_px + 1, spacing_px)
    ]
    rng.shuffle(cells)  # type: ignore[arg-type]
    placed: list[Implant] = []
    remaining = list(specs)
    onset_cycle = itertools.cycle(range(onsets[0], onsets[1] + 1))
    for y0, x0 in cells:
        if not remaining:
            break
        window = (slice(y0, y0 + spacing_px), slice(x0, x0 + spacing_px))
        if exclude is not None and exclude[window].any():
            continue
        spec = remaining[0]
        length, width = spec["length_px"], spec["width_px"]
        vertical = spec["shape"] == "line" and bool(rng.integers(2))
        h, w = (length, width) if vertical else (width, length)
        if h > spacing_px - 2 or w > spacing_px - 2:
            raise ValueError(f"implant {h}x{w} px does not fit a {spacing_px} px cell")
        top = y0 + (spacing_px - h) // 2
        left = x0 + (spacing_px - w) // 2
        rows, cols = np.mgrid[top : top + h, left : left + w]
        rows, cols = rows.ravel(), cols.ravel()
        if valid is not None and not valid[rows, cols].all():
            continue
        remaining.pop(0)
        placed.append(
            Implant(
                id=f"implant-{len(placed):04d}",
                shape=spec["shape"],
                length_px=length,
                width_px=width,
                fill=spec["fill"],
                recovery=spec["recovery"],
                onset=next(onset_cycle),
                rows=rows,
                cols=cols,
            )
        )
    return placed, remaining


def implant(
    coherence: np.ndarray,
    implants: list[Implant],
    grid: ImplantGrid,
    looks: float | None,
    rng: np.random.Generator,
) -> np.ndarray:
    """A copy of ``coherence`` (time, y, x) with every implant written in."""
    out = np.array(coherence, dtype=np.float32, copy=True)
    method = grid.method
    if method == "auto":
        method = "resimulate" if looks else "shift"
    if method == "resimulate" and not looks:
        raise ValueError("resimulate needs effective looks (provenance or an override)")
    for imp in implants:
        weight = cleared_weight(imp.fill, grid.power_ratio)
        for t in range(imp.onset, out.shape[0]):
            forest = out[t, imp.rows, imp.cols].astype(float)
            if t == imp.onset or imp.recovery == "persistent":
                cleared = grid.post_coherence
            else:
                cleared = grid.bare_coherence
            target = np.clip((1 - weight) * forest + weight * cleared, 0.0, 1.0)
            if method == "resimulate":
                new = estimate_coherence(target, int(round(looks or 0)), rng)
            else:
                new = target
            keep = np.isfinite(forest)
            values = out[t, imp.rows, imp.cols]
            values[keep] = new[keep]
            out[t, imp.rows, imp.cols] = values
    return out


def implant_event(imp: Implant, stack: CoherenceStack) -> DisturbanceEvent:
    """The truth record for one implant, in EPSG:4326 like the labels."""
    xs = stack.coherence["x"].values
    ys = stack.coherence["y"].values
    dx = abs(float(xs[1] - xs[0])) / 2
    dy = abs(float(ys[1] - ys[0])) / 2
    x_lo, x_hi = float(xs[imp.cols.min()]) - dx, float(xs[imp.cols.max()]) + dx
    y_vals = (float(ys[imp.rows.min()]), float(ys[imp.rows.max()]))
    footprint = box(x_lo, min(y_vals) - dy, x_hi, max(y_vals) + dy)
    crs = stack.crs
    if crs not in ("EPSG:4326", "unknown"):
        to_wgs84 = Transformer.from_crs(crs, "EPSG:4326", always_xy=True).transform
        from shapely.ops import transform

        footprint = transform(to_wgs84, footprint)
    times = stack.coherence["time"].values
    start = _as_date(times[imp.onset])
    end = _as_date(times[min(imp.onset + 1, len(times) - 1)])
    return DisturbanceEvent(
        id=imp.id,
        geometry=mapping(footprint),
        date_window={"start": start, "end": max(start, end)},  # type: ignore[arg-type]
        event_class="clearing",
        status="confirmed",
        biome="injected",
        evidence_source="injection (synthetic implant)",
    )


def _as_date(value: np.datetime64) -> date:
    return date.fromisoformat(str(np.datetime_as_string(value, unit="D")))


def exclusion_mask(
    detections: list[Detection], stack: CoherenceStack, margin_px: int
) -> np.ndarray:
    """Pixels within ``margin_px`` of anything detected on the untouched stack."""
    xs = stack.coherence["x"].values
    ys = stack.coherence["y"].values
    mask = np.zeros((len(ys), len(xs)), dtype=bool)
    crs = stack.crs
    to_grid = (
        None
        if crs in ("EPSG:4326", "unknown")
        else Transformer.from_crs("EPSG:4326", crs, always_xy=True).transform
    )
    for det in detections:
        geom = shape(det.geometry)
        if to_grid is not None:
            from shapely.ops import transform

            geom = transform(to_grid, geom)
        x_lo, y_lo, x_hi, y_hi = geom.bounds
        cols = np.where((xs >= x_lo) & (xs <= x_hi))[0]
        rows = np.where((ys >= y_lo) & (ys <= y_hi))[0]
        if len(cols) == 0 or len(rows) == 0:
            continue
        r0, r1 = max(rows.min() - margin_px, 0), rows.max() + margin_px + 1
        c0, c1 = max(cols.min() - margin_px, 0), cols.max() + margin_px + 1
        mask[r0:r1, c0:c1] = True
    return mask


def is_background(det: Detection, background: list[Detection], tol_m: float) -> bool:
    """True when ``det`` repeats a detection already made on the untouched stack."""
    from understory_detect.scoring import _distance_m

    centroid = shape(det.geometry).centroid
    return any(_distance_m(centroid, shape(b.geometry).centroid) <= tol_m for b in background)


class ImplantOutcome(BaseModel):
    detector: str
    setting: str
    shape: str
    length_px: int
    width_px: int
    fill: float
    recovery: str
    area_ha: float
    detected: bool
    latency_days: int | None


def stack_area_km2(stack: CoherenceStack) -> float:
    xs = stack.coherence["x"].values
    ys = stack.coherence["y"].values
    return pixel_area_ha(xs, ys, stack.crs) * len(xs) * len(ys) / 100.0


def with_coherence(stack: CoherenceStack, values: np.ndarray) -> CoherenceStack:
    dataset = stack.dataset.copy()
    dataset["coherence"] = xr.DataArray(
        values, dims=stack.coherence.dims, coords=stack.coherence.coords
    )
    return CoherenceStack(dataset, stack.aoi)


def score_trial(
    detections: list[Detection],
    background: list[Detection],
    implants: list[Implant],
    events: list[DisturbanceEvent],
    tolerances: MatchingTolerances,
) -> tuple[dict[str, int | None], int]:
    """Per-implant latency (None = missed), and new detections no implant explains."""
    fresh = [
        d
        for d in detections
        if not is_background(d, background, tolerances.max_centroid_distance_m)
    ]
    matches = match_detections(fresh, events, tolerances)
    latency: dict[str, int | None] = {imp.id: None for imp in implants}
    for det, ev in matches:
        latency[ev.id] = (det.first_seen.date() - ev.date_window.start).days
    return latency, len(fresh) - len(matches)
