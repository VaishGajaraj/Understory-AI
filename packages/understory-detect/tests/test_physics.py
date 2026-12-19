"""The physics-normalized statistic and the v1-physics detector."""

from __future__ import annotations

import json

import numpy as np
import pytest
from understory_core.aoi import AreaOfInterest
from understory_core.stack import CoherenceStack
from understory_detect.baseline import BaselineConfig, anomaly_deficit
from understory_detect.detectors import V1PhysicsDetector, build_detector
from understory_detect.physics import pair_factors_from_attrs, physics_residual, resolve_looks
from understory_detect.scoring import score
from understory_detect.synthetic import (
    PlantedDisturbance,
    SceneConfig,
    generate_scene,
    truth_features,
)
from understory_labels.events import DisturbanceEvent

AOI = AreaOfInterest.model_validate(
    {
        "name": "physics-test",
        "geometry": {
            "type": "Polygon",
            "coordinates": [
                [
                    [-55.025, -7.025],
                    [-54.975, -7.025],
                    [-54.975, -6.975],
                    [-55.025, -6.975],
                    [-55.025, -7.025],
                ]
            ],
        },
    }
)

# A small stress scene: one missed acquisition at pair 6 with a clearing that
# starts on it, plus an untouched control region.
DAYS = [12] * 10
DAYS[6] = 24
STRESS = SceneConfig(
    n_pixels=60,
    n_steps=10,
    looks=50,
    base_coherence=0.62,
    temporal_sigma=0.02,
    b_perp_m=[40.0] * 10,
    temporal_baseline_days=DAYS,
    disturbances=[
        PlantedDisturbance(
            id="clearing", shape="blob", center=(0.5, 0.5), size_px=8, coherence=0.2, from_step=6
        )
    ],
)


def stack_of(scene: SceneConfig) -> CoherenceStack:
    return CoherenceStack(generate_scene(scene), AOI)


def residual_of(stack: CoherenceStack, config: BaselineConfig | None = None):
    attrs = stack.dataset.attrs
    factors = pair_factors_from_attrs(attrs, stack.coherence.sizes["time"], "tree-cover")
    return physics_residual(
        stack.coherence.load(),
        factors,
        config or BaselineConfig(),
        looks_effective=resolve_looks(attrs, None),
        environmental_sigma=0.03,
    )


def test_a_missed_acquisition_is_scene_wide_for_v0_and_invisible_to_v1():
    stack = stack_of(STRESS)
    v0 = anomaly_deficit(stack.coherence.load(), BaselineConfig())
    v1 = residual_of(stack)
    assert float((v0.isel(time=6) > 3).mean()) > 0.5
    assert float((v1.isel(time=6) > 3).mean()) < 0.01


def test_v1_residual_is_roughly_standard_normal_on_quiet_pixels():
    stack = stack_of(STRESS.model_copy(update={"disturbances": []}))
    z = residual_of(stack).isel(time=slice(5, None)).values.ravel()
    z = z[np.isfinite(z)]
    assert abs(float(np.median(z))) < 0.3
    assert 0.6 < float(np.std(z)) < 1.4


def test_tiled_and_untiled_residuals_are_bit_identical():
    stack = stack_of(STRESS.model_copy(update={"n_pixels": 150}))
    whole = residual_of(stack, BaselineConfig(max_working_bytes=1 << 60))
    tiled = residual_of(stack, BaselineConfig(max_working_bytes=64 * 1024))
    assert whole.attrs["n_tiles"] == 1
    assert tiled.attrs["n_tiles"] > 1
    np.testing.assert_array_equal(whole.values, tiled.values)


def test_v1_finds_the_clearing_on_the_stressed_pass_and_v0_loses_the_pass():
    stack = stack_of(STRESS)
    labels = [DisturbanceEvent.from_feature(f) for f in truth_features(STRESS)]
    results = {}
    for name in ("v0-filters", "v1-physics"):
        detector = build_detector(name, {"filters": {"bridge_pixels": 1}})
        detections = detector.detect(stack)
        report = score(
            detections,
            labels,
            benchmark="physics-test",
            detector=name,
            detector_version=detector.version,
            labels_version="test",
            methodology_version="test",
        )
        results[name] = (report, detector.diagnostics)
    v1_report, v1_diag = results["v1-physics"]
    _, v0_diag = results["v0-filters"]
    assert v1_report.event_recall == 1.0
    assert v1_report.false_positives == 0
    assert v1_diag.suppressed_passes == []
    assert len(v0_diag.suppressed_passes) >= 1


def test_geometry_count_must_match_the_time_axis():
    attrs = generate_scene(STRESS).attrs
    with pytest.raises(ValueError, match="geometry for 10 pairs"):
        pair_factors_from_attrs(attrs, 9, "tree-cover")


def test_pairs_without_ephemeris_are_refused_not_defaulted():
    attrs = {"pair_geometry": json.dumps([{"granule_id": "g1", "source": "no-ephemeris"}])}
    with pytest.raises(ValueError, match="no usable geometry"):
        pair_factors_from_attrs(attrs, 1, "tree-cover")


def test_measured_looks_win_over_the_configured_override():
    assert resolve_looks({"looks_effective": 31.0}, 99.0) == 31.0
    assert resolve_looks({"looks_effective": None}, 99.0) == 99.0
    with pytest.raises(ValueError, match="looks_effective"):
        resolve_looks({}, None)


def test_registry_builds_v1_with_validated_config():
    detector = build_detector("v1-physics", {"environmental_sigma": 0.05})
    assert isinstance(detector, V1PhysicsDetector)
    assert detector.config.environmental_sigma == 0.05
    with pytest.raises(ValueError):
        build_detector("v1-physics", {"environmental_sigma": 0.0})


def test_scene_tau_override_changes_long_pairs_only():
    slow = STRESS.model_copy(update={"tau_days": 40.0})
    factors_prior, factors_slow = STRESS.pair_factors(), slow.pair_factors()
    assert factors_slow[0] == pytest.approx(factors_prior[0])
    assert factors_slow[6] > factors_prior[6]


def test_v1_uses_a_prior_file_and_records_it(tmp_path):
    from understory_core.priors import ClassPrior, builtin_priors, save_priors

    priors = builtin_priors().model_copy(
        update={
            "version": "test-slow-forest",
            "classes": {"tree-cover": ClassPrior(tau_days=40.0, ceiling=0.8)},
            "environmental_sigma": 0.02,
        }
    )
    save_priors(priors, tmp_path / "priors.yaml")
    detector = build_detector("v1-physics", {"priors": str(tmp_path / "priors.yaml")})
    assert isinstance(detector, V1PhysicsDetector)
    assert detector.environmental_sigma == 0.02
    detector.detect(stack_of(STRESS))
    assert detector.diagnostics is not None
    assert detector.diagnostics.priors_version == "test-slow-forest"
    assert detector.diagnostics.environmental_sigma == 0.02
    explicit = build_detector(
        "v1-physics", {"priors": str(tmp_path / "priors.yaml"), "environmental_sigma": 0.05}
    )
    assert isinstance(explicit, V1PhysicsDetector) and explicit.environmental_sigma == 0.05


def test_v1_without_priors_uses_the_builtin_set():
    detector = build_detector("v1-physics")
    assert isinstance(detector, V1PhysicsDetector)
    detector.detect(stack_of(STRESS))
    assert detector.diagnostics is not None
    assert detector.diagnostics.priors_version == "v0-literature-priors"
    assert detector.diagnostics.environmental_sigma == 0.03


def test_benchmark_configs_resolve_prior_paths_relative_to_the_config(tmp_path):
    from understory_detect.cli import resolve_config_paths

    resolved = resolve_config_paths({"priors": "data/p.yaml", "land_cover_class": "x"}, tmp_path)
    assert resolved["priors"] == str(tmp_path / "data" / "p.yaml")
    assert resolved["land_cover_class"] == "x"


def test_a_pair_past_the_critical_baseline_is_skipped_not_fatal():
    stack = stack_of(STRESS)
    attrs = stack.dataset.attrs
    factors = pair_factors_from_attrs(attrs, stack.coherence.sizes["time"], "tree-cover")
    factors[3] = 0.0
    z = physics_residual(
        stack.coherence.load(),
        factors,
        BaselineConfig(),
        looks_effective=resolve_looks(attrs, None),
        environmental_sigma=0.03,
    )
    assert np.isnan(z.values[3]).all()
    assert np.isfinite(z.values[-1]).any()


def test_a_non_finite_or_missing_baseline_is_named():
    import json

    stack = stack_of(STRESS)
    records = json.loads(stack.dataset.attrs["pair_geometry"])
    records[2]["b_perp_mid_m"] = float("nan")
    with pytest.raises(ValueError, match="non-finite baseline"):
        pair_factors_from_attrs({"pair_geometry": json.dumps(records)}, len(records), "tree-cover")
    del records[2]["b_perp_mid_m"]
    with pytest.raises(ValueError, match="lacks b_perp_mid_m"):
        pair_factors_from_attrs({"pair_geometry": json.dumps(records)}, len(records), "tree-cover")


def test_a_zero_environmental_sigma_in_the_prior_file_is_refused():
    from understory_detect.detectors import V1PhysicsDetector

    detector = V1PhysicsDetector()
    detector.priors = detector.priors.model_copy(update={"environmental_sigma": 0.0})
    with pytest.raises(ValueError, match="must be positive"):
        _ = detector.environmental_sigma


def test_the_tile_budget_must_be_positive():
    with pytest.raises(ValueError):
        BaselineConfig(max_working_bytes=-1)


def test_a_skipped_pass_is_reported_and_stepped_over(monkeypatch):
    """Persistence must not restart at a pass that could not be scored."""
    import understory_detect.detectors as detectors_module
    from understory_detect.detectors import V1PhysicsDetector

    real = detectors_module.pair_factors_from_attrs

    def zero_one(*args, **kwargs):
        factors = real(*args, **kwargs)
        factors[8] = 0.0
        return factors

    monkeypatch.setattr(detectors_module, "pair_factors_from_attrs", zero_one)
    detector = V1PhysicsDetector()
    detections = detector.detect(stack_of(STRESS))
    assert detector.diagnostics is not None
    skipped = detector.diagnostics.skipped_passes
    assert len(skipped) == 1
    assert detector.diagnostics.n_passes == STRESS.n_steps - 1
    assert detections, "the clearing still confirms across the skipped pass"
