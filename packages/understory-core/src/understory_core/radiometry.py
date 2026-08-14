"""Radiometric provenance: number of looks and the coherence error model.

Every coherence estimate carries estimator bias and variance set by the number
of looks. Downstream statistics (the physics-normalized residual, the
predicted-coherence band) are meaningless without knowing it, so the pipeline
persists two values with every product:

- ``looks_nominal`` — what the processor's multilook window claims (az x rg).
- ``looks_effective`` — what the data supports, estimated empirically. On an
  oversampled grid neighbouring looks are correlated, so nominal looks
  overcount the information content (~1.4x on typical GUNW grids); using them
  would understate ``sigma_gamma`` and overstate every z-score.

The empirical estimate inverts the known zero-coherence bias of the sample
coherence magnitude: over a fully decorrelated reference surface (open water),
the mean of |gamma_hat| depends only on the number of looks. Observing that
mean therefore measures L_eff directly, with no assumption about window size
or grid oversampling.

The familiar form of that bias, E[|gamma_hat|] ~= 0.886 / sqrt(L), is the
large-L limit of the exact result

    E[|gamma_hat|] = (sqrt(pi)/2) * Gamma(L) / Gamma(L + 1/2)

which follows from the zero-coherence density p(g) = 2(L-1) g (1-g^2)^(L-2).
The limit is optimistic at small L — it recovers 3.74 looks from a true 4 —
so this module inverts the exact expression numerically and keeps the
asymptotic constant only as documentation of the limit. At the look counts
GUNW products actually carry the difference is a percent or two, which is
still worth having in a number every downstream sigma divides by.
"""

from __future__ import annotations

import math

import numpy as np
from pydantic import BaseModel

# E[|gamma_hat|] * sqrt(L) for true coherence 0, in the large-L limit: sqrt(pi)/2.
ZERO_COHERENCE_MEAN_COEFF = math.sqrt(math.pi) / 2  # 0.8862...

# Bracket for the numerical inversion. Below L=1 the zero-coherence density is
# not a proper distribution; the upper bound is far past any real multilook.
_MIN_LOOKS, _MAX_LOOKS = 1.0 + 1e-9, 1e7

# Below this the water sample is too thin to invert honestly. The estimate's
# relative error scales ~1/sqrt(n); 1000 samples bounds it around a percent.
MIN_ZERO_COHERENCE_SAMPLES = 1000


class LooksEstimate(BaseModel):
    """An empirical effective-looks measurement and how it was made."""

    looks_effective: float
    n_samples: int
    mean_zero_coherence: float
    method: str = "invert E|gamma|=(sqrt(pi)/2)Gamma(L)/Gamma(L+1/2) over open water"

    model_config = {"frozen": True}


def zero_coherence_mean(looks: float) -> float:
    """Exact E[|gamma_hat|] over a fully decorrelated surface at ``looks``."""
    if looks <= 1.0:
        raise ValueError(f"looks must exceed 1, got {looks}")
    return math.exp(math.lgamma(1.5) + math.lgamma(looks) - math.lgamma(looks + 0.5))


def _invert_zero_coherence_mean(mean: float) -> float:
    """Solve ``zero_coherence_mean(L) = mean`` for L by bisection.

    The mean decreases monotonically in L, so bisection is both sufficient and
    unconditionally stable — no derivative, no starting-point sensitivity.
    """
    low, high = _MIN_LOOKS, _MAX_LOOKS
    if mean >= zero_coherence_mean(low):
        return low
    if mean <= zero_coherence_mean(high):
        return high
    for _ in range(200):
        middle = math.sqrt(low * high)  # geometric: L spans several decades
        if zero_coherence_mean(middle) > mean:
            low = middle
        else:
            high = middle
    return math.sqrt(low * high)


def estimate_effective_looks(
    zero_coherence_samples: np.ndarray,
    *,
    min_samples: int = MIN_ZERO_COHERENCE_SAMPLES,
) -> LooksEstimate:
    """Invert the zero-coherence bias over a fully decorrelated surface.

    ``zero_coherence_samples`` are coherence magnitudes over open water (or an
    equivalently decorrelated reference). NaNs are dropped. Raises
    ``ValueError`` when the sample is too thin or physically implausible —
    an absent estimate is honest, a bad one poisons every downstream sigma.
    """
    finite = np.asarray(zero_coherence_samples, dtype=np.float64)
    finite = finite[np.isfinite(finite)]
    if finite.size < min_samples:
        raise ValueError(
            f"need at least {min_samples} zero-coherence samples to estimate "
            f"effective looks, got {finite.size}"
        )
    mean = float(finite.mean())
    if not 0.0 < mean < 1.0:
        raise ValueError(f"mean zero-coherence magnitude {mean} is not in (0, 1)")
    looks = _invert_zero_coherence_mean(mean)
    return LooksEstimate(
        looks_effective=round(looks, 3),
        n_samples=int(finite.size),
        mean_zero_coherence=round(mean, 5),
    )


def coherence_sigma(gamma: float | np.ndarray, looks_effective: float) -> float | np.ndarray:
    """Cramér–Rao standard deviation of a coherence estimate.

    sigma_gamma = (1 - gamma^2) / sqrt(2 * L_eff) — the denominator uses the
    *effective* looks; nominal looks on an oversampled grid understate sigma
    and inflate every z-score built on it.
    """
    if looks_effective <= 0:
        raise ValueError(f"looks_effective must be positive, got {looks_effective}")
    return (1.0 - np.square(gamma)) / math.sqrt(2.0 * looks_effective)


def simulate_zero_coherence_magnitudes(looks: float, n: int, seed: int = 0) -> np.ndarray:
    """Sample |gamma_hat| for a truly decorrelated scene at a given looks count.

    The estimator's own test harness: draws L-look sample coherence magnitudes
    from independent circular Gaussian speckle, so tests (and calibration
    checks) can verify the inversion round-trips without real water.
    """
    rng = np.random.default_rng(seed)
    l_int = max(1, int(round(looks)))
    a = rng.normal(size=(n, l_int)) + 1j * rng.normal(size=(n, l_int))
    b = rng.normal(size=(n, l_int)) + 1j * rng.normal(size=(n, l_int))
    numerator = np.abs((a * np.conj(b)).sum(axis=1))
    denominator = np.sqrt((np.abs(a) ** 2).sum(axis=1) * (np.abs(b) ** 2).sum(axis=1))
    return (numerator / denominator).astype(np.float64)
