"""Effective looks: the empirical inversion, and what it refuses to guess."""

from __future__ import annotations

import numpy as np
import pytest
from understory_core.radiometry import (
    MIN_ZERO_COHERENCE_SAMPLES,
    ZERO_COHERENCE_MEAN_COEFF,
    coherence_sigma,
    estimate_effective_looks,
    simulate_zero_coherence_magnitudes,
    zero_coherence_mean,
)


@pytest.mark.parametrize("looks", [4, 12, 36])
def test_inversion_recovers_the_looks_it_was_generated_with(looks):
    """The whole point: L_eff is measured, not assumed from window size."""
    samples = simulate_zero_coherence_magnitudes(looks, n=40_000, seed=7)
    estimate = estimate_effective_looks(samples)
    assert estimate.looks_effective == pytest.approx(looks, rel=0.05)
    assert estimate.n_samples == 40_000


def test_oversampling_is_visible_as_fewer_effective_looks():
    """Correlated neighbours make nominal looks overcount.

    Duplicating each sample models a 2x-oversampled grid: twice as many
    "looks" that carry no new information. A nominal count would say 2L; the
    empirical inversion must still report L, because the mean it inverts is
    unchanged.
    """
    samples = simulate_zero_coherence_magnitudes(12, n=20_000, seed=3)
    oversampled = np.repeat(samples, 2)
    nominal_looks = oversampled.size / samples.size * 12  # what a window count claims
    estimate = estimate_effective_looks(oversampled)
    assert estimate.looks_effective == pytest.approx(12, rel=0.05)
    assert estimate.looks_effective < nominal_looks


def test_exact_inversion_beats_the_asymptotic_form_at_small_looks():
    """0.886/sqrt(L) is a large-L limit; at L=4 it under-reports by ~6%.

    The bias matters because every downstream sigma divides by this number,
    so the estimator inverts the exact Gamma-ratio expectation instead.
    """
    mean = zero_coherence_mean(4.0)
    asymptotic = (ZERO_COHERENCE_MEAN_COEFF / mean) ** 2
    assert asymptotic == pytest.approx(3.76, abs=0.05)  # the limit's error
    samples = np.full(MIN_ZERO_COHERENCE_SAMPLES + 1, mean)
    assert estimate_effective_looks(samples).looks_effective == pytest.approx(4.0, rel=1e-3)


def test_zero_coherence_mean_approaches_the_asymptotic_form_at_large_looks():
    for looks in (100.0, 1000.0):
        assert zero_coherence_mean(looks) == pytest.approx(
            ZERO_COHERENCE_MEAN_COEFF / np.sqrt(looks), rel=0.01
        )


def test_thin_sample_is_refused_not_guessed():
    samples = simulate_zero_coherence_magnitudes(12, n=MIN_ZERO_COHERENCE_SAMPLES - 1, seed=1)
    with pytest.raises(ValueError, match="at least"):
        estimate_effective_looks(samples)


def test_nans_are_dropped_before_the_count_is_checked():
    samples = simulate_zero_coherence_magnitudes(12, n=1200, seed=2)
    padded = np.concatenate([samples, np.full(5000, np.nan)])
    estimate = estimate_effective_looks(padded)
    assert estimate.n_samples == 1200


def test_implausible_mean_is_an_error():
    with pytest.raises(ValueError, match="not in"):
        estimate_effective_looks(np.zeros(MIN_ZERO_COHERENCE_SAMPLES + 1))


def test_sigma_follows_the_cramer_rao_form():
    # sigma = (1 - gamma^2) / sqrt(2 L)
    assert coherence_sigma(0.0, 8) == pytest.approx(1.0 / np.sqrt(16))
    assert coherence_sigma(0.5, 8) == pytest.approx(0.75 / np.sqrt(16))
    # Perfectly coherent pixels have no estimator spread.
    assert coherence_sigma(1.0, 8) == pytest.approx(0.0)


def test_sigma_shrinks_as_looks_grow():
    assert coherence_sigma(0.6, 32) < coherence_sigma(0.6, 8)


def test_sigma_rejects_nonpositive_looks():
    """The failure mode this module exists to prevent: a silently huge z."""
    with pytest.raises(ValueError, match="positive"):
        coherence_sigma(0.5, 0)
