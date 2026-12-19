"""The predicted-coherence band and the normalized residual built on it."""

from __future__ import annotations

import numpy as np
import pytest
from understory_core.decorrelation import (
    CLASS_PRIORS,
    CRITICAL_BASELINE_M,
    DEFAULT_CLASS,
    PREDICTION_SIGMA,
    geometric_coherence,
    predict_coherence,
    residual_z,
    temporal_coherence,
)
from understory_core.radiometry import coherence_sigma


def test_geometric_term_falls_linearly_to_zero_at_the_critical_baseline():
    assert geometric_coherence(0.0) == pytest.approx(1.0)
    assert geometric_coherence(CRITICAL_BASELINE_M / 2) == pytest.approx(0.5)
    assert geometric_coherence(CRITICAL_BASELINE_M) == pytest.approx(0.0)


def test_geometric_term_is_clamped_and_sign_independent():
    assert geometric_coherence(2 * CRITICAL_BASELINE_M) == 0.0
    assert geometric_coherence(-300.0) == geometric_coherence(300.0)


def test_temporal_term_decays_exponentially():
    assert temporal_coherence(0.0, 18.0) == pytest.approx(1.0)
    assert temporal_coherence(18.0, 18.0) == pytest.approx(np.exp(-1))
    assert temporal_coherence(36.0, 18.0) < temporal_coherence(12.0, 18.0)


def test_prediction_multiplies_the_three_terms():
    predicted = predict_coherence(
        b_perp_m=300.0, temporal_baseline_days=12, land_cover_class="tree-cover"
    )
    tau, ceiling = CLASS_PRIORS["tree-cover"]
    expected = geometric_coherence(300.0) * temporal_coherence(12, tau) * ceiling
    assert predicted.gamma_pred == pytest.approx(expected, abs=1e-4)
    assert predicted.geometric_term == pytest.approx(geometric_coherence(300.0), abs=1e-4)
    assert predicted.class_ceiling == ceiling


def test_band_brackets_the_point_prediction():
    predicted = predict_coherence(b_perp_m=150.0, temporal_baseline_days=12)
    assert predicted.gamma_pred_low < predicted.gamma_pred < predicted.gamma_pred_high
    assert predicted.gamma_pred_high - predicted.gamma_pred == pytest.approx(
        PREDICTION_SIGMA, abs=1e-4
    )


def test_band_is_clamped_into_physical_range():
    predicted = predict_coherence(
        b_perp_m=0.0, temporal_baseline_days=0, land_cover_class="built-up"
    )
    assert 0.0 <= predicted.gamma_pred_low <= predicted.gamma_pred_high <= 1.0
    water = predict_coherence(b_perp_m=0.0, temporal_baseline_days=12, land_cover_class="water")
    assert water.gamma_pred_low == 0.0


def test_forest_is_predicted_less_coherent_than_bare_ground():
    """The reason a raw coherence level cannot be a detection statistic."""
    forest = predict_coherence(
        b_perp_m=200.0, temporal_baseline_days=12, land_cover_class="tree-cover"
    )
    bare = predict_coherence(
        b_perp_m=200.0, temporal_baseline_days=12, land_cover_class="bare-sparse"
    )
    assert forest.gamma_pred < bare.gamma_pred


def test_same_forest_predicts_lower_coherence_on_a_longer_baseline():
    short = predict_coherence(b_perp_m=50.0, temporal_baseline_days=12)
    long = predict_coherence(b_perp_m=800.0, temporal_baseline_days=12)
    assert long.gamma_pred < short.gamma_pred


def test_unknown_class_falls_back_and_says_so():
    predicted = predict_coherence(
        b_perp_m=100.0, temporal_baseline_days=12, land_cover_class="lunar-regolith"
    )
    assert predicted.land_cover_class == DEFAULT_CLASS
    assert predicted.priors_version


def test_residual_z_is_the_normalized_deficit():
    z = residual_z(gamma_observed=0.30, gamma_predicted=0.60, looks_effective=16)
    expected = (0.60 - 0.30) / coherence_sigma(0.60, 16)
    assert float(z) == pytest.approx(expected)


def test_residual_z_stays_finite_when_a_pixel_reads_one():
    """Sigma comes from the prediction, so an observed 1.0 is not -inf."""
    z = residual_z(gamma_observed=1.0, gamma_predicted=0.7, looks_effective=5.0)
    assert np.isfinite(z)
    assert float(z) < 0
    assert np.isfinite(residual_z(0.9, 1.0, 5.0))


def test_residual_z_sign_matches_the_baseline_deficit_convention():
    """Positive = less coherent than predicted, as anomaly_deficit reports."""
    assert float(residual_z(0.3, 0.6, 16)) > 0
    assert float(residual_z(0.6, 0.3, 16)) < 0
    assert float(residual_z(0.5, 0.5, 16)) == pytest.approx(0.0)


def test_residual_z_is_vectorized_over_a_raster():
    observed = np.array([[0.2, 0.5], [0.7, 0.9]])
    z = residual_z(observed, 0.6, looks_effective=20)
    assert isinstance(z, np.ndarray)
    assert z.shape == observed.shape
    assert z[0, 0] > z[1, 1]


def test_more_looks_make_the_same_drop_more_significant():
    weak = float(residual_z(0.4, 0.6, looks_effective=4))
    strong = float(residual_z(0.4, 0.6, looks_effective=64))
    assert strong > weak


def test_residual_z_refuses_a_nonpositive_looks_count():
    with pytest.raises(ValueError, match="positive"):
        residual_z(0.4, 0.6, looks_effective=0)


def test_pair_factor_is_geometry_times_time_without_the_class_ceiling():
    from understory_core.decorrelation import pair_decorrelation_factor

    tau, _ = CLASS_PRIORS["tree-cover"]
    factor = pair_decorrelation_factor(
        b_perp_m=600.0, temporal_baseline_days=24, land_cover_class="tree-cover"
    )
    assert factor == pytest.approx(geometric_coherence(600.0) * np.exp(-24 / tau))


def test_pair_factor_falls_back_to_forest_for_unknown_classes():
    from understory_core.decorrelation import pair_decorrelation_factor

    assert pair_decorrelation_factor(
        b_perp_m=0.0, temporal_baseline_days=12, land_cover_class="lava-field"
    ) == pair_decorrelation_factor(b_perp_m=0.0, temporal_baseline_days=12)


def test_null_sigma_reduces_to_the_estimator_floor_with_deep_history_and_tiny_environment():
    from understory_core.decorrelation import null_sigma

    sigma = null_sigma(0.6, 50.0, n_history=1e9, environmental_sigma=1e-9)
    assert sigma == pytest.approx((1 - 0.36) / np.sqrt(100.0))


def test_null_sigma_widens_for_thin_history_and_environment():
    from understory_core.decorrelation import null_sigma

    deep = null_sigma(0.6, 50.0, n_history=100, environmental_sigma=0.01)
    thin = null_sigma(0.6, 50.0, n_history=4, environmental_sigma=0.01)
    noisy = null_sigma(0.6, 50.0, n_history=100, environmental_sigma=0.05)
    assert thin > deep
    assert noisy > deep


def test_null_sigma_stays_finite_at_perfect_predicted_coherence():
    from understory_core.decorrelation import null_sigma

    assert null_sigma(1.0, 50.0, n_history=8, environmental_sigma=0.03) == pytest.approx(0.03)


@pytest.mark.parametrize(("looks", "env"), [(0.0, 0.03), (50.0, 0.0)])
def test_null_sigma_refuses_non_positive_inputs(looks, env):
    from understory_core.decorrelation import null_sigma

    with pytest.raises(ValueError):
        null_sigma(0.5, looks, n_history=8, environmental_sigma=env)
