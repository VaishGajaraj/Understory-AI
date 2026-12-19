"""Priors: the coherence estimator's moments, the fit, and the prior file."""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pytest
from understory_core.decorrelation import CLASS_PRIORS, PRIORS_VERSION, pair_decorrelation_factor
from understory_core.priors import (
    ClassPrior,
    PairStats,
    _fit_decay,
    builtin_priors,
    debias,
    estimate_variance,
    expected_estimate,
    fit_priors,
    floor_quantile,
    load_priors,
    save_priors,
)

REPO = Path(__file__).parents[3]


@pytest.mark.parametrize("looks", [5, 20, 50])
def test_estimator_moments_at_zero_coherence_match_closed_forms(looks):
    mean = math.exp(math.lgamma(looks) + math.lgamma(1.5) - math.lgamma(looks + 0.5))
    assert expected_estimate(0.0, looks) == pytest.approx(mean)
    assert estimate_variance(0.0, looks) == pytest.approx(1 / looks - mean**2)
    assert expected_estimate(0.0, looks) == pytest.approx(0.886 / math.sqrt(looks), rel=0.03)


def test_estimator_bias_vanishes_toward_full_coherence():
    assert expected_estimate(0.2, 20) > 0.25
    assert expected_estimate(0.95, 20) == pytest.approx(0.95, abs=0.005)
    assert estimate_variance(0.95, 50) < estimate_variance(0.5, 50)


def test_debias_inverts_the_expected_estimate():
    for gamma in (0.2, 0.45, 0.7, 0.9):
        assert float(debias(expected_estimate(gamma, 30), 30)) == pytest.approx(gamma, abs=0.005)
    assert float(debias(0.05, 30)) == 0.0


def test_floor_quantile_is_the_beta_quantile():
    rng = np.random.default_rng(0)
    sample = np.sqrt(rng.beta(1, 49, size=200_000))
    assert floor_quantile(50) == pytest.approx(np.quantile(sample, 0.95), abs=0.003)


def test_builtin_priors_match_the_code_and_the_committed_file():
    builtin = builtin_priors()
    assert builtin.version == PRIORS_VERSION
    assert {k: (p.tau_days, p.ceiling) for k, p in builtin.classes.items()} == CLASS_PRIORS
    assert load_priors(REPO / "priors" / "v0-literature-priors.yaml") == builtin


def test_prior_falls_back_to_builtin_then_forest():
    fitted = builtin_priors().model_copy(
        update={"classes": {"tree-cover": ClassPrior(tau_days=40, ceiling=0.8)}}
    )
    assert fitted.prior("tree-cover").tau_days == 40
    assert fitted.prior("built-up").tau_days == CLASS_PRIORS["built-up"][0]
    assert fitted.prior("unknown").tau_days == CLASS_PRIORS["tree-cover"][0]


def test_save_and_load_round_trip(tmp_path):
    priors = builtin_priors()
    for name in ("p.yaml", "p.json"):
        save_priors(priors, tmp_path / name)
        assert load_priors(tmp_path / name) == priors


def _stack(days, tau, ceiling, looks, n=40, b_perp=None):
    """Coherence exactly at the estimator's expectation: a noiseless fit target."""
    b_perp = b_perp or [0.0] * len(days)
    values = [
        expected_estimate(
            ceiling * pair_decorrelation_factor(b_perp_m=b, temporal_baseline_days=d, tau_days=tau),
            looks,
        )
        for d, b in zip(days, b_perp, strict=True)
    ]
    return np.broadcast_to(np.array(values)[:, None, None], (len(days), n, n)).copy()


def test_fit_recovers_tau_and_ceiling_across_temporal_baselines():
    days = [12, 24, 12, 36, 12, 48, 12, 12]
    b_perp = [100.0, 400.0, 0.0, 200.0, 50.0, 300.0, 0.0, 0.0]
    coherence = _stack(days, tau=40, ceiling=0.75, looks=30, b_perp=b_perp)
    mask = np.ones(coherence.shape[1:], bool)
    priors = fit_priors(
        coherence,
        {"tree-cover": mask},
        temporal_baseline_days=days,
        b_perp_m=b_perp,
        looks=30,
        version="test",
        source="test",
    )
    forest = priors.classes["tree-cover"]
    assert forest.tau_days == pytest.approx(40, rel=0.03)
    assert forest.ceiling == pytest.approx(0.75, abs=0.01)
    fit = priors.fits[0]
    assert fit.tau_fitted and fit.temporal_baselines_days == [12, 24, 36, 48]
    assert priors.gate4 == "PASS" and priors.environmental_sigma == 0.0
    assert priors.classes["water"] == builtin_priors().classes["water"]


def test_single_temporal_baseline_keeps_the_prior_tau():
    days = [12] * 6
    coherence = _stack(days, tau=40, ceiling=0.6, looks=30)
    priors = fit_priors(
        coherence,
        {"tree-cover": np.ones(coherence.shape[1:], bool)},
        temporal_baseline_days=days,
        b_perp_m=[0.0] * 6,
        looks=30,
        version="test",
        source="test",
    )
    fit = priors.fits[0]
    assert not fit.tau_fitted and "not separable" in fit.tau_note
    assert priors.classes["tree-cover"].tau_days == CLASS_PRIORS["tree-cover"][0]
    # The ceiling absorbs the product, so the 12-day prediction is still right.
    prior = priors.classes["tree-cover"]
    assert prior.ceiling * math.exp(-12 / prior.tau_days) == pytest.approx(
        0.6 * math.exp(-12 / 40), abs=0.01
    )


def test_prior_tau_too_fast_for_the_data_is_raised_not_clipped():
    days = [12] * 6
    coherence = _stack(days, tau=40, ceiling=0.75, looks=30)
    priors = fit_priors(
        coherence,
        {"tree-cover": np.ones(coherence.shape[1:], bool)},
        temporal_baseline_days=days,
        b_perp_m=[0.0] * 6,
        looks=30,
        version="test",
        source="test",
    )
    prior = priors.classes["tree-cover"]
    assert prior.ceiling == 1.0 and prior.tau_days > CLASS_PRIORS["tree-cover"][0]
    assert math.exp(-12 / prior.tau_days) == pytest.approx(0.75 * math.exp(-12 / 40), abs=0.01)
    assert "raised" in priors.fits[0].tau_note


def test_gate4_fails_when_forest_sits_at_the_floor():
    rng = np.random.default_rng(1)
    looks = 20
    days = [12] * 6
    # Fully decorrelated forest: |g_hat|^2 ~ Beta(1, L - 1).
    coherence = np.sqrt(rng.beta(1, looks - 1, size=(6, 30, 30)))
    priors = fit_priors(
        coherence,
        {"tree-cover": np.ones((30, 30), bool)},
        temporal_baseline_days=days,
        b_perp_m=[0.0] * 6,
        looks=looks,
        version="test",
        source="test",
    )
    assert priors.gate4 == "FAIL"
    assert priors.fits[0].fraction_near_floor_shortest == pytest.approx(0.95, abs=0.03)


def test_environmental_term_is_recovered_from_noisy_true_coherence():
    rng = np.random.default_rng(2)
    looks, sigma = 50, 0.05
    truth = np.clip(0.6 + rng.normal(0, sigma, size=(12, 40, 40)), 0, 1)
    s1 = (
        rng.standard_normal((*truth.shape, looks)) + 1j * rng.standard_normal((*truth.shape, looks))
    ) / math.sqrt(2)
    noise = (rng.standard_normal(s1.shape) + 1j * rng.standard_normal(s1.shape)) / math.sqrt(2)
    s2 = truth[..., None] * s1 + np.sqrt(1 - truth[..., None] ** 2) * noise
    coherence = np.abs((s1 * s2.conj()).sum(-1)) / np.sqrt(
        (abs(s1) ** 2).sum(-1) * (abs(s2) ** 2).sum(-1)
    )
    priors = fit_priors(
        coherence,
        {"tree-cover": np.ones((40, 40), bool)},
        temporal_baseline_days=[12] * 12,
        b_perp_m=[0.0] * 12,
        looks=looks,
        version="test",
        source="test",
    )
    assert priors.environmental_sigma == pytest.approx(sigma, abs=0.012)


def test_small_classes_are_skipped_and_lengths_checked():
    coherence = _stack([12, 24], tau=40, ceiling=0.75, looks=30)
    tiny = np.zeros(coherence.shape[1:], bool)
    tiny[:3, :3] = True
    priors = fit_priors(
        coherence,
        {"shrubland": tiny},
        temporal_baseline_days=[12, 24],
        b_perp_m=[0, 0],
        looks=30,
        version="t",
        source="t",
    )
    assert priors.fits == [] and priors.gate4 == "INSUFFICIENT_DATA"
    with pytest.raises(ValueError, match="one temporal"):
        fit_priors(
            coherence,
            {},
            temporal_baseline_days=[12],
            b_perp_m=[0, 0],
            looks=30,
            version="t",
            source="t",
        )


def _pair(t: int, days: float, debiased: float) -> PairStats:
    return PairStats(
        pair=t,
        temporal_baseline_days=days,
        b_perp_m=0.0,
        n_pixels=500,
        median=debiased,
        iqr=0.1,
        fraction_near_floor=0.0,
        debiased_median=debiased,
    )


def test_a_free_ceiling_above_one_refits_tau_at_one():
    """Clipping only the ceiling would leave a slope that predicts ~40% low."""
    stats = [_pair(0, 12, 1.05), _pair(1, 24, 0.62), _pair(2, 36, 0.40)]
    prior, fitted, note, rmse = _fit_decay(stats, ClassPrior(tau_days=30.0, ceiling=0.8))
    assert fitted and prior.ceiling == 1.0
    assert "ceiling 1" in note
    # With the ceiling held at 1, the predictions straddle the data instead of
    # sitting below every point.
    predicted = [math.exp(-d / prior.tau_days) for d in (12, 24, 36)]
    assert predicted[1] == pytest.approx(0.62, rel=0.25)
    assert not all(p < o for p, o in zip(predicted, (1.05, 0.62, 0.40), strict=True))
    assert rmse is not None and rmse < 0.3


def test_floor_pairs_count_in_the_level_at_each_baseline():
    """Three of five 12-day pairs at the floor: the median level is 0, not 0.3."""
    stats = [_pair(t, 12, v) for t, v in enumerate([0, 0, 0, 0.30, 0.35])]
    prior, fitted, note, rmse = _fit_decay(stats, ClassPrior(tau_days=30.0, ceiling=0.8))
    assert not fitted and rmse is None
    assert "floor" in note


def test_fit_priors_refuses_looks_below_two_up_front():
    with pytest.raises(ValueError, match="at least 2"):
        floor_quantile(1.8)


def test_a_baseline_at_the_floor_is_named_in_the_note():
    stats = [
        *[_pair(t, 12, 0.6) for t in range(3)],
        *[_pair(3 + t, 24, 0.3) for t in range(3)],
        *[_pair(6 + t, 48, v) for t, v in enumerate([0, 0, 0.1])],
    ]
    _, fitted, note, _ = _fit_decay(stats, ClassPrior(tau_days=30.0, ceiling=0.8))
    assert fitted
    assert "48-day pairs left out" in note
