"""Injection: implant physics, placement, truth records and scoring."""

from __future__ import annotations

from datetime import datetime

import numpy as np
import pytest
from shapely.geometry import box, mapping, shape
from understory_core.aoi import AreaOfInterest
from understory_core.stack import CoherenceStack
from understory_detect.inject_cli import apply_overrides, min_detectable, setting_label
from understory_detect.injection import (
    Implant,
    ImplantGrid,
    ImplantOutcome,
    Recovery,
    cleared_weight,
    exclusion_mask,
    expand_grid,
    implant,
    implant_event,
    place_implants,
    score_trial,
)
from understory_detect.interface import Detection
from understory_detect.scoring import MatchingTolerances
from understory_detect.synthetic import SceneConfig, generate_scene

SCENE = SceneConfig(n_pixels=60, n_steps=10, disturbances=[])
AOI = AreaOfInterest.model_validate(
    {
        "name": "inj",
        "geometry": mapping(box(SCENE.lon_min, SCENE.lat_min, SCENE.lon_max, SCENE.lat_max)),
    }
)


def stack() -> CoherenceStack:
    return CoherenceStack(generate_scene(SCENE), AOI)


def square(
    onset: int = 5,
    recovery: Recovery = "persistent",
    fill: float = 1.0,
    at: tuple[int, int] = (20, 20),
    size: int = 4,
) -> Implant:
    rows, cols = np.mgrid[at[0] : at[0] + size, at[1] : at[1] + size]
    return Implant(
        "implant-0000", "blob", size, size, fill, recovery, onset, rows.ravel(), cols.ravel()
    )


def test_backscatter_weighting_shrinks_partial_clearings():
    assert cleared_weight(1.0, 0.2) == 1.0
    assert cleared_weight(0.5, 1.0) == pytest.approx(0.5)
    assert cleared_weight(0.5, 0.2) == pytest.approx(1 / 6)


def test_grid_expands_with_blobs_collapsing_width():
    grid = ImplantGrid(
        shapes=["blob", "line"],
        lengths_px=[4],
        widths_px=[1, 2],
        fills=[1.0],
        recovery=["persistent"],
        replicates=2,
    )
    specs = expand_grid(grid)
    assert len(specs) == 2 + 4
    assert {s["width_px"] for s in specs if s["shape"] == "blob"} == {4}


def test_persistent_and_recovering_clearings_differ_after_the_event():
    coh = np.full((10, 30, 30), 0.6, np.float32)
    grid = ImplantGrid(method="shift")
    rng = np.random.default_rng(0)
    persistent = implant(coh, [square(recovery="persistent", at=(5, 5))], grid, None, rng)
    recovering = implant(coh, [square(recovery="drop-recover", at=(5, 5))], grid, None, rng)
    assert persistent[4, 5, 5] == pytest.approx(0.6)
    assert persistent[5, 5, 5] == pytest.approx(0.05) and persistent[9, 5, 5] == pytest.approx(0.05)
    assert recovering[5, 5, 5] == pytest.approx(0.05) and recovering[6, 5, 5] == pytest.approx(0.7)
    assert coh[5, 5, 5] == pytest.approx(0.6), "the input stack is never modified"


def test_resimulation_needs_looks_and_keeps_the_estimator_floor():
    coh = np.full((8, 30, 30), 0.6, np.float32)
    grid = ImplantGrid(method="resimulate")
    with pytest.raises(ValueError, match="looks"):
        implant(coh, [square(at=(5, 5))], grid, None, np.random.default_rng(0))
    out = implant(coh, [square(at=(5, 5), size=10)], grid, 20, np.random.default_rng(0))
    # A fully decorrelated cell reads about 0.886/sqrt(L), never 0.
    assert float(out[6, 5:15, 5:15].mean()) == pytest.approx(0.886 / np.sqrt(20), abs=0.05)


def test_placement_respects_exclusion_validity_and_cycles_onsets():
    specs = [
        {"shape": "blob", "length_px": 3, "width_px": 3, "fill": 1.0, "recovery": "persistent"}
    ] * 9
    exclude = np.zeros((60, 60), bool)
    exclude[:20, :] = True
    valid = np.ones((60, 60), bool)
    valid[40:, 40:] = False
    placed, rest = place_implants(
        specs, (60, 60), (4, 6), 20, np.random.default_rng(1), exclude, valid
    )
    assert len(placed) == 5 and len(rest) == 4
    assert all(imp.rows.min() >= 20 for imp in placed)
    assert all(valid[imp.rows, imp.cols].all() for imp in placed)
    assert sorted({imp.onset for imp in placed}) == [4, 5, 6]


def test_truth_record_covers_the_implant_and_starts_on_its_pair():
    s = stack()
    imp = square(onset=5, at=(10, 30))
    event = implant_event(imp, s)
    center = shape(event.geometry).centroid
    xs, ys = s.coherence["x"].values, s.coherence["y"].values
    assert xs[30] < center.x < xs[33] and ys[13] < center.y < ys[10]
    assert str(event.date_window.start) == str(s.coherence["time"].values[5])[:10]


def test_background_detections_are_excluded_and_never_credited():
    s = stack()
    imp = square(at=(10, 30))
    event = implant_event(imp, s)
    on_implant = Detection(
        id="d1",
        geometry=event.geometry,
        first_seen=datetime.combine(event.date_window.start, datetime.min.time()),
        last_seen=datetime.combine(event.date_window.start, datetime.min.time()),
        score=0.9,
        persistence_passes=2,
    )
    latency, extra = score_trial([on_implant], [], [imp], [event], MatchingTolerances())
    assert latency[imp.id] == 0 and extra == 0
    latency, _ = score_trial([on_implant], [on_implant], [imp], [event], MatchingTolerances())
    assert latency[imp.id] is None
    mask = exclusion_mask([on_implant], s, margin_px=2)
    assert mask[10:14, 30:34].all() and not mask[40:, :].any()


def test_injected_persistent_clearing_is_found_end_to_end():
    from understory_detect.detectors import build_detector
    from understory_detect.injection import with_coherence

    s = stack()
    imp = square(onset=5, at=(20, 20), size=6)
    values = implant(
        s.coherence.values, [imp], ImplantGrid(method="shift"), None, np.random.default_rng(0)
    )
    detector = build_detector("v0-filters")
    background = detector.detect(s)
    latency, _ = score_trial(
        detector.detect(with_coherence(s, values)),
        background,
        [imp],
        [implant_event(imp, s)],
        MatchingTolerances(),
    )
    assert latency[imp.id] is not None


def test_min_detectable_area_requires_every_larger_class_to_be_reliable():
    def outcome(area, hit):
        return ImplantOutcome(
            detector="d",
            setting="s",
            shape="blob",
            length_px=1,
            width_px=1,
            fill=1.0,
            recovery="persistent",
            area_ha=area,
            detected=hit,
            latency_days=None,
        )

    rows = min_detectable([outcome(4, True), outcome(2, False), outcome(1, True)])
    assert rows[0]["min_area_ha"] == 4


def test_sweep_overrides_use_dotted_keys():
    base = {"baseline": {"window_pairs": 8}, "filters": {"min_cluster_pixels": 12}}
    out = apply_overrides(base, {"baseline.anomaly_sigma": 2.5, "filters.min_cluster_pixels": 6.0})
    assert out["baseline"] == {"window_pairs": 8, "anomaly_sigma": 2.5}
    assert out["filters"]["min_cluster_pixels"] == 6 and isinstance(
        out["filters"]["min_cluster_pixels"], int
    )
    assert base["filters"]["min_cluster_pixels"] == 12
    assert setting_label({"filters.min_cluster_pixels": 6}) == "min_cluster_pixels=6"
    assert setting_label({}) == "as configured"
