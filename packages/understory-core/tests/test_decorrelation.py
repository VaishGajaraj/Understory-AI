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
    expected = (0.60 - 0.30) / coherence_sigma(0.30, 16)
    assert float(z) == pytest.approx(expected)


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
