"""Predicted coherence: the decorrelation budget a pair is expected to spend.

Observed coherence alone cannot say whether a scene changed. A pine-oak pixel
at gamma = 0.45 is unremarkable on a 24-day pair and alarming on a 12-day one,
and the difference is the pair, not the forest. So the pipeline predicts what
coherence a pair *should* show from metadata it already carries, and the
detection statistic becomes a normalized residual rather than a raw level:

    gamma_pred = gamma_geometric * gamma_temporal * gamma_class
    z = (gamma_pred - gamma_obs) / sigma_gamma,  sigma_gamma = (1-gamma^2)/sqrt(2 L_eff)

Each factor is deliberately the simplest defensible form (CLAUDE.md: legible
statistics before ML), and every coefficient is a named constant here rather
than a magic number in a detector:

- **Geometric**: the standard baseline-decorrelation ratio, gamma_geo =
  max(0, 1 - |B_perp| / B_critical), with B_critical from the radar
  parameters. At L-band B_critical is several kilometres, so on NISAR's
  orbital tube this term is a small correction — which is exactly why a
  kilometre-scale baseline is a defect signal (understory_core.geometry) and
  not a hard case to model.
- **Temporal**: exponential decay exp(-dt / tau) with a per-class time
  constant. Forest decorrelates in weeks, bare ground in months.
- **Class**: a per-class zero-lag coherence ceiling — volume scattering in
  canopy never reaches the coherence of bare rock however short the baseline.
  The model has no long-lag floor term; the global Sentinel-1 coherence data
  set fits (1 - rho_inf) exp(-t / tau) + rho_inf instead (see
  understory_core.public_coherence).

The band is a *prediction with an uncertainty*, not a point value: predicting
gamma exactly would be a physics claim this project has not earned. The
uncertainty travels with it so a residual can be honest about what it does not
know, and the whole thing is re-fit against real data once a stack exists
(that fit is the paper's contribution; these priors are the starting point).
"""

from __future__ import annotations

import math

import numpy as np
from pydantic import BaseModel, Field

# NISAR L-band: 1257.5 MHz center frequency (24 cm wavelength).
L_BAND_WAVELENGTH_M = 0.238
# Critical baseline: the baseline at which geometric decorrelation is total.
# Placeholder. It was scaled from pixel posting, but it depends on range
# bandwidth, incidence and slant range, and must be recomputed from NISAR's
# bandwidth and geometry before any geometric term is trusted.
CRITICAL_BASELINE_M = 6000.0

# Per-land-cover priors: (temporal decay constant in days, zero-lag ceiling).
# Uncited placeholders, not literature values: no source is recorded for any
# of them. They exist so the pipeline runs before a real stack does; the
# benchmark re-fits them (understory-priors fit) and every report records
# which set was used. Real C-band decay times are far shorter (median tau of
# about 1-6 days over forest; results/public-coherence).
CLASS_PRIORS: dict[str, tuple[float, float]] = {
    "tree-cover": (18.0, 0.72),
    "shrubland": (30.0, 0.80),
    "grassland": (22.0, 0.78),
    "cropland": (12.0, 0.70),
    "built-up": (400.0, 0.95),
    "bare-sparse": (250.0, 0.92),
    "water": (0.5, 0.05),
    "herbaceous-wetland": (10.0, 0.55),
    "mangroves": (16.0, 0.68),
    "moss-lichen": (60.0, 0.85),
    "snow-ice": (2.0, 0.20),
}
DEFAULT_CLASS = "tree-cover"

# One-sigma spread on the prediction itself, per class, before measurement
# noise. Wide on purpose: these are priors, not a fitted model.
PREDICTION_SIGMA = 0.10

PRIORS_VERSION = "v0-literature-priors"


class PredictedCoherence(BaseModel):
    """A predicted-coherence band for one pair and land-cover class."""

    gamma_pred: float = Field(ge=0.0, le=1.0)
    gamma_pred_low: float = Field(ge=0.0, le=1.0)
    gamma_pred_high: float = Field(ge=0.0, le=1.0)
    geometric_term: float
    temporal_term: float
    class_ceiling: float
    land_cover_class: str
    priors_version: str = PRIORS_VERSION

    model_config = {"frozen": True}


def geometric_coherence(b_perp_m: float, critical_baseline_m: float = CRITICAL_BASELINE_M) -> float:
    """Baseline-decorrelation factor, clamped to [0, 1]."""
    if critical_baseline_m <= 0:
        raise ValueError("critical baseline must be positive")
    return float(max(0.0, 1.0 - abs(b_perp_m) / critical_baseline_m))


def temporal_coherence(days: float, tau_days: float) -> float:
    """Exponential temporal-decorrelation factor."""
    if tau_days <= 0:
        raise ValueError("temporal decay constant must be positive")
    return float(math.exp(-abs(days) / tau_days))


def resolve_class(land_cover_class: str) -> str:
    """The prior class actually used: unknown classes fall back to forest."""
    return land_cover_class if land_cover_class in CLASS_PRIORS else DEFAULT_CLASS


def pair_decorrelation_factor(
    *,
    b_perp_m: float,
    temporal_baseline_days: float,
    land_cover_class: str = DEFAULT_CLASS,
    critical_baseline_m: float = CRITICAL_BASELINE_M,
    tau_days: float | None = None,
) -> float:
    """The pair-dependent part of the budget: gamma_geometric * gamma_temporal.

    This is what changes from one pair to the next over the same pixel, and so
    what a per-pixel baseline must divide out before comparing pairs. The class
    ceiling is deliberately excluded: it is a property of the pixel, not of the
    pair, and the physics-normalized detector estimates it per pixel from the
    pixel's own history rather than trusting a land-cover prior.

    ``tau_days`` overrides the class prior, for a re-fit prior set
    (``understory_core.priors``).
    """
    tau = tau_days if tau_days is not None else CLASS_PRIORS[resolve_class(land_cover_class)][0]
    return geometric_coherence(b_perp_m, critical_baseline_m) * temporal_coherence(
        temporal_baseline_days, tau
    )


def null_sigma(
    gamma_predicted: float | np.ndarray,
    looks_effective: float,
    *,
    n_history: float | np.ndarray,
    environmental_sigma: float,
) -> float | np.ndarray:
    """Standard deviation of observed coherence under "nothing happened".

    Three independent terms, added in quadrature:

    - estimator noise at the predicted coherence, (1 - gamma^2)/sqrt(2 L_eff):
      under the null hypothesis the observation is drawn around the
      prediction, so the prediction (not the observation) sets the spread;
    - the uncertainty of a per-pixel ceiling estimated as a median of
      ``n_history`` prior pairs, which inflates the estimator term by
      pi / (2 n) (asymptotic variance of a sample median, relative to a mean);
    - an environmental term for real coherence fluctuation the estimator model
      does not describe (moisture, wind, phenology). It is a prior, re-fit
      from data like the class priors above, and must be positive so a pixel
      predicted at gamma = 1 never yields an infinite z.
    """
    if environmental_sigma <= 0:
        raise ValueError("environmental_sigma must be positive")
    if looks_effective <= 0:
        raise ValueError("looks_effective must be positive")
    gamma = np.clip(np.asarray(gamma_predicted, dtype=float), 0.0, 1.0)
    n = np.maximum(np.asarray(n_history, dtype=float), 1.0)
    estimator = (1.0 - gamma**2) / math.sqrt(2.0 * looks_effective)
    return np.sqrt(estimator**2 * (1.0 + math.pi / (2.0 * n)) + environmental_sigma**2)


def predict_coherence(
    *,
    b_perp_m: float,
    temporal_baseline_days: float,
    land_cover_class: str = DEFAULT_CLASS,
    critical_baseline_m: float = CRITICAL_BASELINE_M,
    tau_days: float | None = None,
    ceiling: float | None = None,
) -> PredictedCoherence:
    """Predicted coherence band for one pair over one land-cover class.

    Unknown classes fall back to the forest prior rather than raising: an
    unmodelled class should widen nothing silently, and the returned record
    names the class actually used. ``tau_days`` and ``ceiling`` override the
    built-in prior, for a detector running on a re-fit prior set.
    """
    resolved = resolve_class(land_cover_class)
    builtin_tau, builtin_ceiling = CLASS_PRIORS[resolved]
    tau = builtin_tau if tau_days is None else tau_days
    ceiling = builtin_ceiling if ceiling is None else ceiling
    geometric = geometric_coherence(b_perp_m, critical_baseline_m)
    temporal = temporal_coherence(temporal_baseline_days, tau)
    gamma = geometric * temporal * ceiling
    return PredictedCoherence(
        gamma_pred=round(min(max(gamma, 0.0), 1.0), 4),
        gamma_pred_low=round(min(max(gamma - PREDICTION_SIGMA, 0.0), 1.0), 4),
        gamma_pred_high=round(min(max(gamma + PREDICTION_SIGMA, 0.0), 1.0), 4),
        geometric_term=round(geometric, 4),
        temporal_term=round(temporal, 4),
        class_ceiling=ceiling,
        land_cover_class=resolved,
    )


# Coherence above which the estimator sigma is held, so z stays finite at 1.
# A numerical guard on the Cramer-Rao formula, not a detection tunable: it
# changes no z for predictions below 0.99, so it does not belong in config.
MAX_SIGMA_COHERENCE = 0.99


def residual_z(
    gamma_observed: float | np.ndarray,
    gamma_predicted: float | np.ndarray,
    looks_effective: float,
) -> float | np.ndarray:
    """The physics-normalized detection statistic.

    z = (gamma_pred - gamma_obs) / sigma_gamma, positive where the scene is
    *less* coherent than its decorrelation budget predicts — the sign
    convention of ``understory_detect.baseline.anomaly_deficit``, so the two
    statistics stay comparable.

    sigma_gamma is built from the *predicted* coherence, as in
    ``null_sigma``: under "nothing happened" the observation is drawn around
    the prediction, and a sigma built from the observation goes to zero (and
    z to infinity) whenever a pixel reads 1. The prediction is held below 1
    for the same reason. It uses the *effective* looks; passing nominal looks
    here is the mistake this module and ``radiometry`` exist to prevent, so a
    non-positive looks count is an error rather than a silently huge z.
    """
    from understory_core.radiometry import coherence_sigma

    predicted = np.asarray(gamma_predicted, dtype=float)
    sigma = coherence_sigma(np.clip(predicted, 0.0, MAX_SIGMA_COHERENCE), looks_effective)
    return (predicted - np.asarray(gamma_observed, dtype=float)) / sigma
