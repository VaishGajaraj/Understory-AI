"""End-to-end detector test on an in-memory synthetic stack.

Mirrors the toy benchmark's physics at unit-test scale: a persistent line must
be detected as one event with sensible dates; a one-pass blob must be filtered.
"""

from datetime import datetime, timedelta

import numpy as np
import pandas as pd
import pytest
import xarray as xr
from pyproj import Transformer
from shapely.geometry import shape
from understory_core.aoi import AreaOfInterest
from understory_core.stack import CoherenceStack
from understory_detect.detectors import V0FilterDetector, build_detector

TIMES = pd.date_range("2026-01-01", periods=8, freq="12D")


def synthetic_stack() -> CoherenceStack:
    rng = np.random.default_rng(42)
    n = 40
    values = 0.7 + rng.normal(0, 0.04, size=(len(TIMES), n, n)).astype(np.float32)
    # persistent diagonal line from t5, 2 px wide, 20 px long
    idx = np.arange(10, 30)
    for t in range(5, len(TIMES)):
        values[t, idx, idx] = 0.2
        values[t, idx + 1, idx] = 0.2
    # transient blob at t5 only
    values[5, 2:8, 30:36] = 0.3

    dataset = xr.Dataset(
        {"coherence": (("time", "y", "x"), values)},
        coords={
            "time": TIMES,
            "y": np.linspace(-6.99, -7.01, n),
            "x": np.linspace(-55.01, -54.99, n),
        },
    )
    aoi = AreaOfInterest(
        name="unit-test",
        geometry={
            "type": "Polygon",
            "coordinates": [
                [
                    [-55.01, -6.99],
                    [-54.99, -6.99],
                    [-54.99, -7.01],
                    [-55.01, -7.01],
                    [-55.01, -6.99],
                ]
            ],
        },
    )
    return CoherenceStack(dataset, aoi)


def test_detects_persistent_line_and_ignores_transient_blob():
    detections = V0FilterDetector().detect(synthetic_stack())
    assert len(detections) == 1
    det = detections[0]

    # The detection sits on the injected line (centroid near the diagonal).
    centroid = shape(det.geometry).centroid
    assert -55.005 < centroid.x < -54.995
    assert -7.005 < centroid.y < -6.995

    # Line appears at t5; persistence confirms it one pass later at t6.
    expected_times = [datetime(2026, 1, 1) + timedelta(days=12 * i) for i in range(8)]
    assert det.first_seen == expected_times[6]
    assert det.last_seen == expected_times[7]
    assert det.persistence_passes == 2
    assert det.score > 0.5
    assert det.area_ha is not None and det.area_ha > 0


def test_quiet_stack_yields_no_detections():
    rng = np.random.default_rng(3)
    n = 30
    values = 0.7 + rng.normal(0, 0.04, size=(len(TIMES), n, n)).astype(np.float32)
    dataset = xr.Dataset(
        {"coherence": (("time", "y", "x"), values)},
        coords={
            "time": TIMES,
            "y": np.linspace(-6.99, -7.01, n),
            "x": np.linspace(-55.01, -54.99, n),
        },
    )
    stack = CoherenceStack(dataset, synthetic_stack().aoi)
    assert V0FilterDetector().detect(stack) == []


def test_valid_mask_suppresses_detections_outside_forest():
    stack = synthetic_stack()
    n = stack.coherence.sizes["y"]
    # Mask out everything — detector must emit nothing even though the line is there.
    mask = xr.DataArray(
        np.zeros((n, n), dtype=bool),
        dims=("y", "x"),
        coords={"y": stack.coherence["y"], "x": stack.coherence["x"]},
    )
    assert V0FilterDetector().detect(stack.with_valid_mask(mask)) == []


def test_projected_stack_exports_wgs84_geometry_and_metric_area():
    source = synthetic_stack()
    transformer = Transformer.from_crs("EPSG:4326", "EPSG:32721", always_xy=True)
    x_projected = [transformer.transform(float(lon), -7.0)[0] for lon in source.coherence.x]
    y_projected = [transformer.transform(-55.0, float(lat))[1] for lat in source.coherence.y]
    projected_ds = source.dataset.assign_coords(x=x_projected, y=y_projected)
    projected_ds.attrs["crs"] = "EPSG:32721"

    detections = V0FilterDetector().detect(CoherenceStack(projected_ds, source.aoi))
    assert len(detections) == 1
    centroid = shape(detections[0].geometry).centroid
    assert -55.005 < centroid.x < -54.995
    assert -7.005 < centroid.y < -6.995
    assert detections[0].area_ha is not None and detections[0].area_ha > 0


def test_detector_thresholds_are_loaded_from_config():
    detector = build_detector(
        "v0-filters",
        {"filters": {"min_cluster_pixels": 10_000}},
    )
    assert detector.detect(synthetic_stack()) == []


def test_scene_wide_rain_pass_is_suppressed_but_road_survives():
    """A pass where rain decorrelates the whole scene must produce no events
    of its own, and a road persisting into clean later passes still confirms."""
    rng = np.random.default_rng(11)
    n = 40
    values = 0.7 + rng.normal(0, 0.04, size=(len(TIMES), n, n)).astype(np.float32)
    idx = np.arange(10, 30)
    for t in range(5, len(TIMES)):  # road from t5 onward
        values[t, idx, idx] = 0.2
        values[t, idx + 1, idx] = 0.2
    values[4] = 0.25 + rng.normal(0, 0.05, size=(n, n))  # scene-wide rain at t4

    dataset = xr.Dataset(
        {"coherence": (("time", "y", "x"), values)},
        coords={
            "time": TIMES,
            "y": np.linspace(-6.99, -7.01, n),
            "x": np.linspace(-55.01, -54.99, n),
        },
    )
    stack = CoherenceStack(dataset, synthetic_stack().aoi)
    detections = V0FilterDetector().detect(stack)
    assert len(detections) == 1  # the road, nothing from the rain pass
    assert detections[0].persistence_passes >= 2


def clearing_scene(rain: tuple[int, ...], n_passes: int = 16) -> CoherenceStack:
    """Forest with a 10 x 10-pixel clearing from pass 9, and rain over the whole scene."""
    rng = np.random.default_rng(3)
    n = 60
    values = 0.6 + rng.normal(0, 0.04, size=(n_passes, n, n)).astype(np.float32)
    values[9:, 20:30, 20:30] -= 0.3
    for t in rain:
        values[t] = 0.2 + rng.normal(0, 0.04, size=(n, n))
    dataset = xr.Dataset(
        {"coherence": (("time", "y", "x"), values)},
        coords={
            "time": pd.date_range("2026-01-01", periods=n_passes, freq="12D"),
            "y": np.linspace(-6.99, -7.01, n),
            "x": np.linspace(-55.01, -54.99, n),
        },
    )
    return CoherenceStack(dataset, synthetic_stack().aoi)


@pytest.mark.parametrize("rain", [(5, 7), (4, 6, 8), (10, 12)])
def test_rain_passes_do_not_hide_a_clearing(rain):
    """Rain before a clearing must not widen its baseline, nor rain after it reset the count."""
    dry = V0FilterDetector()
    expected = dry.detect(clearing_scene(()))
    wet = V0FilterDetector()
    found = wet.detect(clearing_scene(rain))
    assert len(expected) == len(found) == 1
    assert (found[0].area_ha or 0.0) >= 0.8 * (expected[0].area_ha or 1e9)
    assert wet.diagnostics is not None
    dates = [str(t)[:10] for t in clearing_scene(rain).coherence["time"].values]
    assert wet.diagnostics.suppressed_passes == [dates[t] for t in rain]
    assert wet.diagnostics.n_passes == len(wet.diagnostics.candidate_fraction_by_pass) == 16
    assert all(wet.diagnostics.candidate_fraction_by_pass[t] > 0.10 for t in rain)


def test_a_lasting_scene_wide_change_enters_the_baseline():
    """Leaf fall is not weather: after it, the baseline follows and clearings still show."""
    scene = clearing_scene((), n_passes=22)
    values = scene.dataset["coherence"].values
    values[9:, 20:30, 20:30] += 0.3  # move the clearing to the new season
    values[6:] -= 0.25
    values[16:, 20:30, 20:30] -= 0.3
    detector = V0FilterDetector()
    found = detector.detect(scene)
    assert detector.diagnostics is not None
    assert len(detector.diagnostics.suppressed_passes) >= 3
    assert len(found) == 1 and str(found[0].first_seen)[:10] >= "2026-07-11"
