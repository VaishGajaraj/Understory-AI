import numpy as np
import pytest
from understory_detect.synthetic import (
    TOY_SCENE,
    PlantedDisturbance,
    SceneConfig,
    generate_scene,
    truth_features,
)
from understory_labels.events import DisturbanceEvent


def test_generation_is_deterministic():
    a = generate_scene(TOY_SCENE)
    b = generate_scene(TOY_SCENE)
    assert np.array_equal(a.coherence.values, b.coherence.values)


def test_planted_disturbance_lowers_coherence():
    scene = SceneConfig(
        disturbances=[PlantedDisturbance(id="d1", shape="blob", size_px=10, from_step=4)]
    )
    ds = generate_scene(scene)
    n = scene.n_pixels
    cy = cx = int(0.5 * (n - 1))
    inside_after = float(ds.coherence.values[5, cy, cx])
    inside_before = float(ds.coherence.values[2, cy, cx])
    assert inside_after < 0.4
    assert inside_before > 0.5


def test_transient_disturbance_is_single_step():
    scene = SceneConfig(
        disturbances=[
            PlantedDisturbance(id="d1", shape="blob", size_px=10, from_step=4, persistent=False)
        ]
    )
    ds = generate_scene(scene)
    n = scene.n_pixels
    cy = cx = int(0.5 * (n - 1))
    assert float(ds.coherence.values[4, cy, cx]) < 0.4
    assert float(ds.coherence.values[5, cy, cx]) > 0.5


def test_truth_features_validate_as_label_events():
    features = truth_features(TOY_SCENE)
    events = [DisturbanceEvent.from_feature(f) for f in features]
    statuses = {e.id: e.status for e in events}
    assert statuses["toy-road-001"] == "confirmed"  # persistent -> confirmed
    assert statuses["toy-rain-001"] == "rejected"  # transient -> rejected
    assert all(e.area_ha and e.area_ha > 0 for e in events)


def test_line_width_controls_footprint():
    from understory_detect.synthetic import _footprint

    narrow = PlantedDisturbance(id="n", shape="line", size_px=10, width_px=1)
    wide = PlantedDisturbance(id="w", shape="line", size_px=10, width_px=3)
    assert len(_footprint(narrow, 50)[0]) == 10
    assert len(_footprint(wide, 50)[0]) == 30


def test_fill_fraction_dilutes_coherence_drop():
    diluted = PlantedDisturbance(id="d", shape="blob", size_px=10, fill_fraction=0.25)
    full = PlantedDisturbance(id="f", shape="blob", size_px=10, fill_fraction=1.0)
    assert diluted.effective_coherence(0.7) == 0.25 * 0.2 + 0.75 * 0.7
    assert full.effective_coherence(0.7) == 0.2
    # The diluted scene's disturbed cells sit much closer to background.
    scene = SceneConfig(disturbances=[diluted])
    ds = generate_scene(scene)
    cy = cx = int(0.5 * (scene.n_pixels - 1))
    assert float(ds.coherence.values[6, cy, cx]) > 0.45


def test_edge_clipped_footprint_has_no_duplicate_pixels():
    """Clipping at the grid edge must not double-count cells — label areas
    are derived from the index count."""
    from understory_detect.synthetic import _footprint

    edge = PlantedDisturbance(id="e", shape="line", center=(0.02, 0.02), size_px=20, width_px=2)
    ys, xs = _footprint(edge, 100)
    assert len(ys) == len(set(zip(ys.tolist(), xs.tolist(), strict=True)))


def test_speckle_estimator_reproduces_the_zero_coherence_bias():
    from understory_core.radiometry import zero_coherence_mean
    from understory_detect.synthetic import estimate_coherence

    rng = np.random.default_rng(0)
    estimates = estimate_coherence(np.zeros(20000), 25, rng)
    assert estimates.mean() == pytest.approx(zero_coherence_mean(25), rel=0.02)


def test_speckle_estimator_spread_matches_the_analytic_sigma():
    from understory_detect.synthetic import estimate_coherence

    rng = np.random.default_rng(1)
    gamma, looks = 0.6, 50
    estimates = estimate_coherence(np.full(20000, gamma), looks, rng)
    assert estimates.mean() == pytest.approx(gamma, abs=0.02)
    assert estimates.std() == pytest.approx((1 - gamma**2) / np.sqrt(2 * looks), rel=0.1)


def test_missed_acquisition_chains_later_pairs_and_lowers_that_pass():
    days = [12, 12, 24, 12]
    scene = SceneConfig(n_steps=4, temporal_baseline_days=days, temporal_sigma=0.0)
    times = scene.times()
    assert [(b - a).days for a, b in zip(times[:-1], times[1:], strict=True)] == days[:-1]
    means = generate_scene(scene).coherence.mean(("y", "x")).values
    assert means[2] < 0.6 * means[1]
    assert means[3] == pytest.approx(means[1], abs=0.01)


def test_geometry_scenes_record_schema_2_geometry_and_known_looks():
    import json

    scene = SceneConfig(n_steps=3, looks=20, b_perp_m=[10.0, 900.0, 10.0])
    attrs = generate_scene(scene).attrs
    geometry = json.loads(attrs["pair_geometry"])
    assert [g["b_perp_mid_m"] for g in geometry] == [10.0, 900.0, 10.0]
    assert {g["source"] for g in geometry} == {"synthetic-geometry"}
    assert attrs["looks_effective"] == 20.0
    assert attrs["looks_effective_method"]


def test_per_pair_lists_must_match_the_number_of_pairs():
    with pytest.raises(ValueError, match="b_perp_m"):
        SceneConfig(n_steps=4, b_perp_m=[0.0, 0.0])


def test_legacy_scenes_are_unchanged_by_the_radar_options():
    legacy = generate_scene(TOY_SCENE)
    assert legacy.attrs["looks_effective"] is None
    assert '"no-ephemeris"' in legacy.attrs["pair_geometry"]
