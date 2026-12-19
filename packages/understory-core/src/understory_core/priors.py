"""Versioned coherence priors, and re-fitting them from a real stack.

The physics-normalized detector divides each pair by a predicted temporal
decorrelation exp(-dt / tau). The literature tau values in
``understory_core.decorrelation.CLASS_PRIORS`` are starting points; the first
real stack should replace them. This module makes that replacement a file
rather than a code change:

- a :class:`PriorSet` is a named, versioned set of per-class tau and ceiling
  values, plus an environmental noise term, that a detector config can point
  at and every report records;
- :func:`fit_priors` re-fits a prior set from a coherence stack and a
  per-pixel land-cover map, and records how each number was obtained.

**The estimator bias.** Sample coherence over L looks is biased upward: a
fully decorrelated cell reads about 0.886/sqrt(L), not 0. Fitting a decay to
raw medians would mistake that floor for coherence that never decays. So
medians are de-biased first by inverting the estimator's expected value
(Touzi et al. 1999, IEEE TGRS 37(1)):

    E|g_hat| = Gamma(L) Gamma(3/2) / Gamma(L + 1/2) * (1 - g^2)^L
               * 3F2(3/2, L, L; L + 1/2, 1; g^2)

Inverting the mean at a median is an approximation; it is the right size of
correction, not an exact one.

**What a stack can identify.** tau and the ceiling separate only when the
stack holds pairs of at least two temporal baselines (a missed acquisition
gives a 24-day pair; skip pairs give more). A stack of 12-day pairs alone
identifies only their product, so the fit keeps the prior tau, fits the
ceiling, and says so.

**Gate 4.** A clearing drives coherence to the estimator floor. If standing
forest already sits there on the shortest pairs, a drop is invisible, and
the AOI cannot carry an L-band coherence benchmark. The verdict is computed
from the fraction of forest pixels indistinguishable from fully decorrelated
ground (below the 95th percentile of the zero-coherence estimator).
"""

from __future__ import annotations

import json
import math
from collections.abc import Sequence
from functools import lru_cache
from pathlib import Path
from typing import Literal

import numpy as np
import yaml
from pydantic import BaseModel, Field
from scipy.special import gammaln

from understory_core.decorrelation import (
    CLASS_PRIORS,
    DEFAULT_CLASS,
    PRIORS_VERSION,
    geometric_coherence,
)

# Fewer pixels than this in a class on a pair and its statistics are noise.
MIN_CLASS_PIXELS = 50
# Pairs per temporal baseline needed to estimate environmental spread.
MIN_PAIRS_FOR_SPREAD = 4
# Gate-4 thresholds on the forest fraction indistinguishable from the floor at
# the shortest temporal baseline. Project choices, stated before real data:
# under a quarter, a drop to the floor stands out; over half, it cannot.
GATE4_PASS_MAX_FLOOR_FRACTION = 0.25
GATE4_FAIL_MIN_FLOOR_FRACTION = 0.50
FOREST_CLASS = DEFAULT_CLASS
TAU_BOUNDS_DAYS = (1.0, 5000.0)

Gate4 = Literal["PASS", "MARGINAL", "FAIL", "INSUFFICIENT_DATA"]


class ClassPrior(BaseModel):
    tau_days: float = Field(gt=0)
    ceiling: float = Field(gt=0, le=1)

    model_config = {"frozen": True}


class PairStats(BaseModel):
    """One class on one pair."""

    pair: int
    temporal_baseline_days: float
    b_perp_m: float
    n_pixels: int
    median: float
    iqr: float
    fraction_near_floor: float
    debiased_median: float

    model_config = {"frozen": True}


class ClassFit(BaseModel):
    """How one class's prior was obtained, so a reader can judge it."""

    land_cover_class: str
    n_pixels: int
    temporal_baselines_days: list[float]
    tau_fitted: bool
    tau_note: str
    ceiling_fitted: bool
    rmse_log: float | None
    environmental_sigma: float | None
    fraction_near_floor_shortest: float | None
    pairs: list[PairStats]

    model_config = {"frozen": True}


class PriorSet(BaseModel):
    """A named, versioned set of decorrelation priors."""

    version: str
    source: str
    classes: dict[str, ClassPrior]
    environmental_sigma: float | None = None
    looks_effective: float | None = None
    gate4: Gate4 | None = None
    fits: list[ClassFit] = Field(default_factory=list)

    model_config = {"frozen": True}

    def prior(self, land_cover_class: str) -> ClassPrior:
        """This set's prior for a class, else the built-in one, else forest."""
        if land_cover_class in self.classes:
            return self.classes[land_cover_class]
        builtin = builtin_priors().classes
        return builtin.get(land_cover_class, builtin[DEFAULT_CLASS])


def builtin_priors() -> PriorSet:
    return PriorSet(
        version=PRIORS_VERSION,
        source="literature-scale starting points (understory_core.decorrelation)",
        classes={k: ClassPrior(tau_days=t, ceiling=c) for k, (t, c) in CLASS_PRIORS.items()},
    )


def load_priors(path: str | Path) -> PriorSet:
    text = Path(path).read_text()
    data = json.loads(text) if str(path).endswith(".json") else yaml.safe_load(text)
    return PriorSet.model_validate(data)


def save_priors(priors: PriorSet, path: str | Path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = priors.model_dump(mode="json")
    if path.suffix == ".json":
        path.write_text(json.dumps(data, indent=2) + "\n")
    else:
        path.write_text(yaml.safe_dump(data, sort_keys=False))


# --- The coherence estimator -------------------------------------------------


def estimate_moment(gamma: float, looks: float, order: int = 1) -> float:
    """E|g_hat|^n of the sample-coherence magnitude over ``looks`` looks.

    Touzi et al. (1999): E|g_hat|^n = Gamma(L) Gamma(1 + n/2) / Gamma(L + n/2)
    * (1 - g^2)^L * 3F2(1 + n/2, L, L; L + n/2, 1; g^2), summed in log space.
    """
    if looks < 2:
        raise ValueError("looks must be at least 2")
    half = order / 2.0
    g2 = min(max(float(gamma), 0.0), 0.999999) ** 2
    lead = gammaln(looks) + gammaln(1 + half) - gammaln(looks + half) + looks * math.log1p(-g2)
    if g2 == 0.0:
        return float(math.exp(lead))
    # Series terms peak near k ~ L g^2 / (1 - g^2); sum well past the peak.
    n_terms = int(min(400_000, 50 + 12 * (looks * g2 + 10) / (1.0 - g2)))
    k = np.arange(n_terms, dtype=float)
    log_terms = (
        gammaln(1 + half + k)
        - gammaln(1 + half)
        + 2 * (gammaln(looks + k) - gammaln(looks))
        - (gammaln(looks + half + k) - gammaln(looks + half))
        - 2 * gammaln(k + 1)
        + k * math.log(g2)
    )
    peak = float(log_terms.max())
    return float(math.exp(lead + peak) * np.exp(log_terms - peak).sum())


def expected_estimate(gamma: float, looks: float) -> float:
    """E|g_hat|: what the estimator reads, on average, at true coherence gamma."""
    return estimate_moment(gamma, looks, 1)


def estimate_variance(gamma: float, looks: float) -> float:
    """Var|g_hat| at true coherence gamma (exact, not the large-L approximation)."""
    return max(estimate_moment(gamma, looks, 2) - expected_estimate(gamma, looks) ** 2, 0.0)


@lru_cache(maxsize=32)
def _estimate_curve(looks: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    truth = np.concatenate([np.linspace(0.0, 0.95, 191), np.linspace(0.951, 0.999, 49)])
    mean = np.array([expected_estimate(g, looks) for g in truth])
    variance = np.array([estimate_variance(g, looks) for g in truth])
    return truth, mean, variance


def debias(gamma_hat: float | np.ndarray, looks: float) -> np.ndarray:
    """Invert E|g_hat| = gamma_hat; values at or below the floor map to 0."""
    truth, expected, _ = _estimate_curve(round(float(looks), 1))
    return np.interp(np.asarray(gamma_hat, dtype=float), expected, truth, left=0.0, right=truth[-1])


def estimator_variance_at(gamma_hat: np.ndarray, looks: float) -> np.ndarray:
    """Estimator variance for cells whose typical reading is ``gamma_hat``."""
    truth, _, variance = _estimate_curve(round(float(looks), 1))
    return np.interp(debias(gamma_hat, looks), truth, variance)


def floor_quantile(looks: float, q: float = 0.95) -> float:
    """Quantile ``q`` of |g_hat| over a fully decorrelated cell.

    At gamma = 0, |g_hat|^2 ~ Beta(1, L - 1), so the quantile is closed-form.
    """
    if looks < 2:
        # Same bound as the estimator model, so fit_priors fails here, with a
        # clear message, rather than deep inside the debias curve.
        raise ValueError("looks must be at least 2")
    return float(math.sqrt(1.0 - (1.0 - q) ** (1.0 / (looks - 1.0))))


# --- Fitting -------------------------------------------------------------------


def pair_stats(
    coherence: np.ndarray,
    mask: np.ndarray,
    temporal_baseline_days: Sequence[float],
    b_perp_m: Sequence[float],
    looks: float,
) -> list[PairStats]:
    """Per-pair coherence distribution for one class (pixels in ``mask``)."""
    floor = floor_quantile(looks)
    out = []
    for t in range(coherence.shape[0]):
        values = coherence[t][mask]
        values = values[np.isfinite(values)]
        if values.size < MIN_CLASS_PIXELS:
            continue
        q25, q50, q75 = np.quantile(values, [0.25, 0.5, 0.75])
        geo = geometric_coherence(b_perp_m[t])
        out.append(
            PairStats(
                pair=t,
                temporal_baseline_days=float(temporal_baseline_days[t]),
                b_perp_m=float(b_perp_m[t]),
                n_pixels=int(values.size),
                median=round(float(q50), 4),
                iqr=round(float(q75 - q25), 4),
                fraction_near_floor=round(float((values <= floor).mean()), 4),
                debiased_median=round(float(debias(q50, looks)) / max(geo, 1e-6), 4),
            )
        )
    return out


def _fit_decay(
    stats: list[PairStats], prior: ClassPrior, *, at_floor: bool = False
) -> tuple[ClassPrior, bool, str, float | None]:
    # The level at each baseline is the median over every pair, floor pairs
    # included: dropping them first would take the median of the survivors
    # and make a mostly decorrelated class look well correlated.
    by_dt: dict[float, list[float]] = {}
    for s in stats:
        by_dt.setdefault(s.temporal_baseline_days, []).append(max(s.debiased_median, 0.0))
    medians = {d: float(np.median(v)) for d, v in by_dt.items()}
    kept = sorted(d for d, m in medians.items() if m > 0)
    if not kept:
        return prior, False, "every pair sits at the estimator floor; prior kept", None
    # A baseline whose median sits at the floor has no measurable level (its
    # log is undefined), so it cannot enter the fit; say so in the note,
    # because those are the baselines that show the strongest decay.
    floored = sorted(d for d, m in medians.items() if m <= 0)
    floored_note = (
        f"; {', '.join(f'{d:g}' for d in floored)}-day pairs left out, their median at "
        "the estimator floor"
        if floored
        else ""
    )
    dts = np.array(kept)
    level = np.array([medians[d] for d in kept])
    weight = np.array([len(by_dt[d]) for d in kept], dtype=float)
    log_level = np.log(level)
    if at_floor:
        note = (
            "half or more of the class is at the estimator floor on the shortest pairs: "
            "a decay fitted to medians there measures noise; prior tau kept, ceiling fitted"
        )
    elif dts.size >= 2:
        slope, intercept = np.polyfit(dts, log_level, 1, w=np.sqrt(weight))
        if slope < 0:
            tau = float(np.clip(-1.0 / slope, *TAU_BOUNDS_DAYS))
            ceiling = float(np.clip(math.exp(intercept), 1e-3, 1.0))
            note = f"fitted across temporal baselines {', '.join(f'{d:g}' for d in dts)} days"
            if intercept > 0:
                # The free fit wants a ceiling above 1. Clipping the ceiling
                # alone would leave tau from the free slope and bias every
                # prediction low, so re-fit tau with the ceiling held at 1:
                # log(level) = -dt / tau, weighted least squares through 0.
                rate = -float(np.sum(weight * dts * log_level)) / float(np.sum(weight * dts**2))
                if rate <= 0:
                    tau = TAU_BOUNDS_DAYS[1]
                else:
                    tau = float(np.clip(1.0 / rate, *TAU_BOUNDS_DAYS))
                ceiling = 1.0
                note += "; the free fit implied a ceiling above 1, so tau re-fitted at ceiling 1"
            residual = log_level - (math.log(ceiling) - dts / tau)
            rmse = float(np.sqrt(np.average(residual**2, weights=weight)))
            return (
                ClassPrior(tau_days=round(tau, 2), ceiling=round(ceiling, 4)),
                True,
                note + floored_note,
                round(rmse, 4),
            )
        note = "no decay across temporal baselines; prior tau kept, ceiling fitted"
    elif len({s.temporal_baseline_days for s in stats}) > 1:
        note = (
            f"only the {dts[0]:g}-day pairs rise above the estimator floor: tau and ceiling "
            "not separable; prior tau kept, ceiling fitted"
        )
    else:
        note = (
            f"only {dts[0]:g}-day pairs: tau and ceiling not separable; "
            "prior tau kept, ceiling fitted"
        )
    tau = prior.tau_days
    ceiling = float(np.average(level * np.exp(dts / tau), weights=weight))
    if ceiling > 1.0:
        # The prior tau decays faster than the data allow even at a perfect
        # ceiling. Keep the product right: the smallest tau with ceiling 1.
        reference_dt = float(np.average(dts, weights=weight))
        reference_level = float(np.exp(np.average(log_level, weights=weight)))
        tau = float(
            np.clip(-reference_dt / math.log(min(reference_level, 0.999)), *TAU_BOUNDS_DAYS)
        )
        note += (
            f"; prior tau implied a ceiling above 1, so tau raised to {tau:.1f} days at ceiling 1"
        )
        ceiling = 1.0
    ceiling = float(np.clip(ceiling, 1e-3, 1.0))
    residual = log_level - (math.log(ceiling) - dts / tau)
    rmse = float(np.sqrt(np.average(residual**2, weights=weight)))
    return (
        ClassPrior(tau_days=round(tau, 2), ceiling=round(ceiling, 4)),
        False,
        note + floored_note,
        round(rmse, 4),
    )


def environmental_spread(
    coherence: np.ndarray, mask: np.ndarray, temporal_baseline_days: Sequence[float], looks: float
) -> float | None:
    """Coherence spread beyond the estimator's, on the shortest pairs.

    Per pixel, the sample variance over time of pairs sharing the shortest
    temporal baseline, minus the estimator's exact variance at that pixel's
    median reading. The class value is the square root of the mean excess,
    with the top 5% of pixels dropped so a disturbance's step does not count
    as weather. The mean, not the median: excess variance is unbiased per
    pixel but skewed, and a median of it reads near zero for small terms.
    """
    dts = np.asarray(temporal_baseline_days, dtype=float)
    shortest = np.flatnonzero(dts == dts.min())
    if shortest.size < MIN_PAIRS_FOR_SPREAD:
        return None
    series = coherence[shortest][:, mask]
    finite = np.isfinite(series).all(axis=0)
    series = series[:, finite]
    if series.shape[1] < MIN_CLASS_PIXELS:
        return None
    variance = series.var(axis=0, ddof=1)
    excess = variance - estimator_variance_at(np.median(series, axis=0), looks)
    excess = excess[variance <= np.quantile(variance, 0.95)]
    return round(float(math.sqrt(max(float(excess.mean()), 0.0))), 4)


def gate4_verdict(fits: list[ClassFit]) -> Gate4:
    forest = next((f for f in fits if f.land_cover_class == FOREST_CLASS), None)
    if forest is None or forest.fraction_near_floor_shortest is None:
        return "INSUFFICIENT_DATA"
    fraction = forest.fraction_near_floor_shortest
    if fraction <= GATE4_PASS_MAX_FLOOR_FRACTION:
        return "PASS"
    if fraction >= GATE4_FAIL_MIN_FLOOR_FRACTION:
        return "FAIL"
    return "MARGINAL"


def fit_priors(
    coherence: np.ndarray,
    class_masks: dict[str, np.ndarray],
    *,
    temporal_baseline_days: Sequence[float],
    b_perp_m: Sequence[float],
    looks: float,
    version: str,
    source: str,
    base: PriorSet | None = None,
) -> PriorSet:
    """Re-fit a prior set from a (time, y, x) coherence stack.

    Classes with too few pixels keep the base prior and get no fit record.
    The environmental term is the forest class's if it was measured, else
    the median over classes.
    """
    base = base or builtin_priors()
    n_pairs = coherence.shape[0]
    if len(temporal_baseline_days) != n_pairs or len(b_perp_m) != n_pairs:
        raise ValueError("need one temporal and one perpendicular baseline per pair")
    classes = dict(base.classes)
    fits: list[ClassFit] = []
    for name, mask in class_masks.items():
        stats = pair_stats(coherence, mask, temporal_baseline_days, b_perp_m, looks)
        if not stats:
            continue
        shortest = min(s.temporal_baseline_days for s in stats)
        floor_fractions = [
            s.fraction_near_floor for s in stats if s.temporal_baseline_days == shortest
        ]
        at_floor = float(np.median(floor_fractions)) >= GATE4_FAIL_MIN_FLOOR_FRACTION
        prior, tau_fitted, note, rmse = _fit_decay(stats, base.prior(name), at_floor=at_floor)
        classes[name] = prior
        fits.append(
            ClassFit(
                land_cover_class=name,
                n_pixels=int(mask.sum()),
                temporal_baselines_days=sorted({s.temporal_baseline_days for s in stats}),
                tau_fitted=tau_fitted,
                tau_note=note,
                ceiling_fitted=True,
                rmse_log=rmse,
                environmental_sigma=environmental_spread(
                    coherence, mask, temporal_baseline_days, looks
                ),
                fraction_near_floor_shortest=round(float(np.median(floor_fractions)), 4),
                pairs=stats,
            )
        )
    sigmas = {
        f.land_cover_class: f.environmental_sigma for f in fits if f.environmental_sigma is not None
    }
    environmental = sigmas.get(FOREST_CLASS)
    if environmental is None and sigmas:
        environmental = round(float(np.median(list(sigmas.values()))), 4)
    return PriorSet(
        version=version,
        source=source,
        classes=classes,
        environmental_sigma=environmental,
        looks_effective=looks,
        gate4=gate4_verdict(fits),
        fits=fits,
    )
