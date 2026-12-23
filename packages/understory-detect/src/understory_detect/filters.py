"""The three v0 false-alarm filters, in order of cheapness.

1. Persistence — the anomaly recurs across >= 2 consecutive pairs. The single
   most powerful false-alarm cut available at zero model complexity: weather
   decorrelation is transient, a road is not.
2. Spatial clustering — minimum contiguous area; isolated pixels are noise.
3. Geometry — elongation/linearity scoring favoring road- and trail-shaped
   features over diffuse natural blobs.
"""

from __future__ import annotations

import numpy as np
import xarray as xr
from pydantic import BaseModel, Field
from scipy import ndimage

# 8-connectivity: diagonal pixels belong to the same feature (roads run diagonally).
CONNECTIVITY = np.ones((3, 3), dtype=int)


def label_components(mask: np.ndarray) -> tuple[np.ndarray, int]:
    """8-connected component labeling (typed wrapper over scipy.ndimage.label)."""
    from typing import cast

    return cast(tuple[np.ndarray, int], ndimage.label(mask, structure=CONNECTIVITY))


class FilterConfig(BaseModel):
    # >= 1 enforced: persistence is the single most powerful false-alarm cut
    # available, and a config of 0 would disable it silently rather than loudly.
    min_persistence_pairs: int = Field(default=2, ge=1)
    min_cluster_pixels: int = Field(default=12, ge=1)
    min_linearity: float = 0.0  # 0 disables the geometry cut; tune on the benchmark
    # Scene guard: when more than this fraction of scored pixels goes anomalous
    # in a single pass, that pass is weather/ionosphere, not thirty
    # simultaneous logging events — suppress it wholesale. 1.0 disables.
    max_scene_fraction: float = Field(default=0.10, gt=0.0, le=1.0)
    # The guard's fraction is over the pixels a pass scored. A pass that
    # scored less than this share of the valid area (a swath edge, a mostly
    # empty pass) falls back to the whole valid area as denominator, so a few
    # dozen scored pixels holding one real clearing cannot read as weather.
    guard_min_scored_share: float = Field(default=0.5, ge=0.0, le=1.0)
    # Suppressed passes in runs up to this long are weather: they leave the
    # baseline and the persistence count, as if the satellite had missed them.
    # A longer run is a change of season, which the baseline has to learn.
    max_weather_run_pairs: int = Field(default=2, ge=0)
    # Morphological closing radius (pixels) applied before clustering. Speckle
    # punches single-pixel holes in thin features, so one road can survive
    # clustering as two "events" — one match and one false positive. 0
    # disables (the v0 default); radius 1 bridges one-pixel gaps.
    bridge_pixels: int = Field(default=0, ge=0)


def scored_per_pass(
    candidates: xr.DataArray,
    valid: xr.DataArray | None = None,
    scored: xr.DataArray | None = None,
    *,
    min_scored_share: float = 0.5,
) -> xr.DataArray:
    """How many pixels each pass actually scored: the scene guard's denominator.

    ``scored`` is a (time, y, x) mask of pixels with a finite statistic in that
    pass. Without it every (valid) pixel counts, which dilutes a pass that
    covers only part of the area. A pass that scored less than
    ``min_scored_share`` of the valid area uses the valid area instead: with
    so few pixels a local clearing can fill the fraction on its own.
    """
    base = valid if valid is not None else xr.ones_like(candidates.isel(time=0), dtype=bool)
    n_valid = int(base.sum())
    whole = xr.full_like(candidates["time"], n_valid, dtype=int)
    if scored is None:
        return whole
    mask = scored.where(valid, other=False) if valid is not None else scored
    per_pass = mask.sum(("y", "x"))
    return per_pass.where(per_pass >= min_scored_share * n_valid, whole)


def scene_guard(
    candidates: xr.DataArray,
    max_fraction: float,
    valid: xr.DataArray | None = None,
    scored: xr.DataArray | None = None,
    *,
    min_scored_share: float = 0.5,
) -> tuple[xr.DataArray, list[str]]:
    """Suppress passes where the anomaly is scene-wide.

    Human disturbance is spatially bounded; rain, soil-moisture change, and
    ionospheric activity decorrelate broad swaths at once. When the anomalous
    fraction of scored pixels in one pass exceeds ``max_fraction``, the whole
    pass is treated as an environmental event and dropped from candidacy —
    the fourth filter, and the cheapest possible weather join (it needs no
    weather data at all).

    The fraction is over the pixels that pass scored (``scored``, when given),
    so a weather pass over part of the area is not diluted by pixels it never
    covered.

    Returns (guarded candidates, ISO dates of suppressed passes). A genuine
    disturbance persisting into clean later passes still confirms there,
    because the detectors take weather passes out of the baseline and the
    persistence count (``detectors.set_weather_aside``).
    """
    masked = candidates.where(valid, other=False) if valid is not None else candidates
    counts = masked.sum(("y", "x"))
    denominator = scored_per_pass(candidates, valid, scored, min_scored_share=min_scored_share)
    # A pass that scored nothing has nothing to suppress.
    fraction = (counts / denominator.where(denominator > 0)).fillna(0.0)
    keep = fraction <= max_fraction
    suppressed = [
        str(t)[:10] for t, k in zip(candidates["time"].values, keep.values, strict=True) if not k
    ]
    return candidates.where(keep, other=False), suppressed


def weather_passes(suppressed: np.ndarray, max_run: int) -> np.ndarray:
    """The suppressed passes (boolean, by pass) that sit in runs of at most ``max_run``."""
    from typing import cast

    labels = cast(tuple[np.ndarray, int], ndimage.label(suppressed))[0].astype(np.int64)
    lengths = np.bincount(labels)
    return suppressed & (lengths[labels] <= max_run)


def persistence_filter(candidates: xr.DataArray, min_pairs: int) -> xr.DataArray:
    """Keep pixels anomalous in >= min_pairs consecutive timesteps.

    A pixel survives at time t if every step in [t - min_pairs + 1, t] was a
    candidate.

    Done as a chain of shifted ANDs rather than a rolling sum. ``rolling().sum()``
    upcasts the boolean mask to float64 and materializes a (time, y, x, window)
    array, which costs ~16x the mask; over a real frame that was 1.5 GB of
    float64 arithmetic to answer a question about booleans. This holds at most
    two boolean arrays at once and gives identical results.
    """
    if min_pairs < 1:
        raise ValueError(
            f"min_pairs must be >= 1, got {min_pairs} — a non-positive persistence window "
            "would disable the filter rather than widen it"
        )
    if min_pairs == 1:
        # Every candidate survives, but return a copy: the old rolling
        # implementation always produced a fresh array, and aliasing the
        # caller's mask here would let a downstream in-place write reach back
        # into it.
        return candidates.copy()
    surviving = candidates
    for offset in range(1, min_pairs):
        surviving = surviving & candidates.shift(time=offset, fill_value=False)
    return surviving


def bridge_gaps(mask: xr.DataArray, radius: int) -> xr.DataArray:
    """Per timestep, morphological closing with a (2r+1)-square element.

    Closing (dilate then erode) fills gaps narrower than the element without
    growing isolated features, so it joins a speckle-fragmented road without
    inventing area around clean blobs. Radius 0 returns the mask unchanged.
    """
    if radius == 0:
        return mask
    structure = np.ones((2 * radius + 1, 2 * radius + 1), dtype=bool)

    def _one(step: np.ndarray) -> np.ndarray:
        # Pad so features touching the edge are not eroded by the border.
        padded = np.pad(step, radius, mode="constant", constant_values=False)
        closed = ndimage.binary_closing(padded, structure=structure)
        return closed[radius:-radius, radius:-radius] | step

    return xr.apply_ufunc(
        _one,
        mask.load(),
        input_core_dims=[["y", "x"]],
        output_core_dims=[["y", "x"]],
        vectorize=True,
    )


def cluster_filter(mask: xr.DataArray, min_pixels: int) -> xr.DataArray:
    """Per timestep, drop connected components smaller than min_pixels.

    Loads the mask into memory: connected-component labeling needs whole
    scenes, and a boolean mask is 32x smaller than the coherence stack it came
    from. Real-scale runs parallelize per tile upstream, not here.
    """
    mask = mask.load()

    def _one(step: np.ndarray) -> np.ndarray:
        labels, n = label_components(step)
        if n == 0:
            return np.zeros_like(step, dtype=bool)
        sizes = np.bincount(labels.ravel())
        keep = sizes >= min_pixels
        keep[0] = False  # background
        return keep[labels]

    return xr.apply_ufunc(
        _one,
        mask,
        input_core_dims=[["y", "x"]],
        output_core_dims=[["y", "x"]],
        vectorize=True,
    )


def linearity_score(component_mask: np.ndarray) -> float:
    """Elongation of one connected component in [0, 1].

    From the principal axes of the component's second moments: ~1 for a
    road-like line, ~0 for a compact blob.
    """
    ys, xs = np.nonzero(component_mask)
    if len(ys) < 3:
        return 0.0
    coords = np.stack([ys - ys.mean(), xs - xs.mean()])
    cov = coords @ coords.T / len(ys)
    eigvals = np.sort(np.linalg.eigvalsh(cov))
    major = eigvals[-1]
    if major <= 0:
        return 0.0
    minor = max(eigvals[0], 0.0)
    return float(1.0 - np.sqrt(minor / major))
