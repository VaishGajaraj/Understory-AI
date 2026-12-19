"""The physics-normalized detection statistic (detector ``v1-physics``).

Raw coherence mixes two things: what the ground did, and what the pair's
geometry and time span cost before the ground did anything. A 24-day pair (one
missed acquisition) or a baseline excursion lowers coherence across a whole
scene. The v0 baseline sees that as an anomaly everywhere, the scene guard
then throws the pass away, and any real event that started on that pass is
lost or delayed. The v1 statistic removes the pair's cost first:

1. ``f_t = gamma_geometric(B_perp_t) * gamma_temporal(dt_t)`` per pair, from
   the stack's own per-pair provenance and the versioned priors in
   ``understory_core.decorrelation``.
2. Normalized history ``n_t = gamma_obs_t / f_t``; its trailing median over
   prior pairs estimates the pixel's own coherence ceiling (no land-cover
   ceiling prior is trusted).
3. Prediction ``gamma_pred_t = ceiling_t * f_t``.
4. ``z_t = (gamma_pred_t - gamma_obs_t) / sigma_null_t``, where sigma_null is
   the analytic estimator spread at the prediction for the stack's effective
   looks, widened for the ceiling estimate and an environmental prior
   (``understory_core.decorrelation.null_sigma``).

The rolling ceiling is the same tiled, memory-bounded robust baseline v0 uses,
so tiling stays exact per pixel. Tiles are sized with the baseline's measured
memory factor, which does not count the prediction, history count and sigma
arrays this path adds per tile, so peak memory here can run above
``BaselineConfig.max_working_bytes``; budget headroom for v1 runs.

Known limitation, stated where the code is: the sample-coherence estimator is
biased upward at low coherence, so dividing a biased value by ``f_t`` slightly
over-corrects deep-decorrelation pairs. The synthetic benchmark simulates that
bias deliberately so the detector is tested against it rather than around it.
"""

from __future__ import annotations

import json
import logging
from typing import Any

import numpy as np
import xarray as xr
from understory_core.decorrelation import null_sigma, pair_decorrelation_factor

from understory_detect.baseline import BaselineConfig, _baseline_slab, _tiles

# Geometry sources the statistic can use. "no-ephemeris" and "unavailable"
# records are refused rather than defaulted: a pair whose geometry is unknown
# is exactly the pair whose budget cannot be predicted.
USABLE_GEOMETRY_SOURCES = frozenset({"computed-from-orbit-ephemeris", "synthetic-geometry"})

logger = logging.getLogger(__name__)


def pair_factors_from_attrs(
    attrs: dict[str, Any], n_pairs: int, land_cover_class: str, *, tau_days: float | None = None
) -> np.ndarray:
    """Per-pair decorrelation factors from a stack's ``pair_geometry`` attribute."""
    raw = attrs.get("pair_geometry")
    records = json.loads(raw) if isinstance(raw, str) else (raw or [])
    if len(records) != n_pairs:
        raise ValueError(
            f"stack carries geometry for {len(records)} pairs but has {n_pairs} timesteps; "
            "the physics-normalized detector needs one geometry record per pair"
        )
    factors = []
    for record in records:
        if record.get("source") not in USABLE_GEOMETRY_SOURCES:
            raise ValueError(
                f"pair {record.get('granule_id', '?')} has no usable geometry "
                f"(source: {record.get('source', 'missing')}); the physics-normalized detector "
                "cannot predict its decorrelation budget. Use v0-filters for this stack."
            )
        missing = [k for k in ("b_perp_mid_m", "temporal_baseline_days") if record.get(k) is None]
        if missing:
            raise ValueError(
                f"pair {record.get('granule_id', '?')} geometry lacks {', '.join(missing)}; "
                "rebuild the stack so every pair carries its baseline"
            )
        b_perp, days = float(record["b_perp_mid_m"]), float(record["temporal_baseline_days"])
        if not (np.isfinite(b_perp) and np.isfinite(days)):
            raise ValueError(
                f"pair {record.get('granule_id', '?')} has a non-finite baseline "
                f"(B_perp {b_perp}, {days} days); its decorrelation budget is undefined"
            )
        factors.append(
            pair_decorrelation_factor(
                b_perp_m=b_perp,
                temporal_baseline_days=days,
                land_cover_class=land_cover_class,
                tau_days=tau_days,
            )
        )
    return np.asarray(factors, dtype=float)


def resolve_looks(attrs: dict[str, Any], override: float | None) -> float:
    """The effective looks the residual divides by: measured first, else configured."""
    measured = attrs.get("looks_effective")
    if measured is not None:
        return float(measured)
    if override is not None:
        return float(override)
    raise ValueError(
        "stack has no measured looks_effective and the detector config sets none; "
        "measure it with CoherenceStack.with_effective_looks (nominal looks overstate z)"
    )


def physics_residual(
    coherence: xr.DataArray,
    factors: np.ndarray,
    config: BaselineConfig,
    *,
    looks_effective: float,
    environmental_sigma: float,
) -> xr.DataArray:
    """(time, y, x) physics-normalized residual in null-hypothesis sigmas.

    Positive = less coherent than the pair's predicted budget. NaN where the
    pixel has fewer than ``config.min_history_pairs`` prior observations.
    """
    return physics_parts(
        coherence,
        factors,
        config,
        looks_effective=looks_effective,
        environmental_sigma=environmental_sigma,
        keep_predicted=False,
    )["z"]


def physics_parts(
    coherence: xr.DataArray,
    factors: np.ndarray,
    config: BaselineConfig,
    *,
    looks_effective: float,
    environmental_sigma: float,
    keep_predicted: bool = True,
) -> xr.Dataset:
    """The residual ``z`` and, unless told not to, the prediction behind it.

    Evidence extraction needs the predicted coherence beside the residual;
    detection does not, and skips the second full-size array.
    """
    if factors.shape != (coherence.sizes["time"],):
        raise ValueError(
            f"expected {coherence.sizes['time']} pair factors, got shape {factors.shape}"
        )
    if not np.all(np.isfinite(factors)):
        raise ValueError("a pair's decorrelation factor is not finite; check its geometry")
    unscorable = factors <= 0
    if unscorable.any():
        # At or past the critical baseline the pair predicts no coherence at
        # all: it cannot be scored, but the other passes can. It drops out of
        # the history too (NaN), rather than aborting the whole stack.
        logger.warning(
            "%d pair(s) at or past the critical baseline cannot be scored and are skipped: %s",
            int(unscorable.sum()),
            [str(t)[:10] for t in coherence["time"].values[unscorable]],
        )
    usable = np.where(unscorable, np.nan, factors)

    tiles = _tiles(coherence, config)
    z = np.empty(coherence.shape, dtype=coherence.dtype)
    kept = np.empty(coherence.shape, dtype=coherence.dtype) if keep_predicted else None
    f = xr.DataArray(usable, dims=("time",), coords={"time": coherence["time"]})
    for tile in tiles:
        window = coherence.isel(y=slice(tile.y0, tile.y1), x=slice(tile.x0, tile.x1))
        normalized = window / f
        ceiling = _baseline_slab(normalized, config)["mean"]
        n_history = (
            normalized.notnull()
            .shift(time=1, fill_value=False)
            .rolling(time=config.window_pairs, min_periods=1)
            .sum()
        )
        predicted = (ceiling * f).clip(0.0, 1.0)
        sigma = null_sigma(
            predicted.values,
            looks_effective,
            n_history=n_history.values,
            environmental_sigma=environmental_sigma,
        )
        z[:, tile.y0 : tile.y1, tile.x0 : tile.x1] = (predicted.values - window.values) / sigma
        if kept is not None:
            kept[:, tile.y0 : tile.y1, tile.x0 : tile.x1] = predicted.values

    variables = {
        "z": xr.DataArray(
            z,
            dims=coherence.dims,
            coords=coherence.coords,
            name="physics_residual",
            attrs={
                **coherence.attrs,
                "n_tiles": len(tiles),
                "skipped_passes": [str(t)[:10] for t in coherence["time"].values[unscorable]],
            },
        )
    }
    if kept is not None:
        variables["predicted"] = xr.DataArray(kept, dims=coherence.dims, coords=coherence.coords)
    return xr.Dataset(variables)
