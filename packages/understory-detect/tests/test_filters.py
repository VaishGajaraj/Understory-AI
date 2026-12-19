import numpy as np
import pandas as pd
import xarray as xr
from understory_detect.filters import cluster_filter, linearity_score, persistence_filter


def mask_from(values: np.ndarray) -> xr.DataArray:
    t, ny, nx = values.shape
    return xr.DataArray(
        values.astype(bool),
        dims=("time", "y", "x"),
        coords={
            "time": pd.date_range("2026-01-01", periods=t, freq="12D"),
            "y": np.arange(ny),
            "x": np.arange(nx),
        },
    )


def test_persistence_kills_transients():
    values = np.zeros((4, 2, 2))
    values[1, 0, 0] = 1  # one-off blip
    values[2:, 1, 1] = 1  # persistent from t2
    result = persistence_filter(mask_from(values), min_pairs=2)
    assert not result.values[:, 0, 0].any()
    assert bool(result.values[3, 1, 1])


def test_cluster_filter_drops_small_components():
    values = np.zeros((1, 10, 10))
    values[0, 0, 0] = 1  # lone pixel
    values[0, 5:8, 5:8] = 1  # 9-pixel block
    result = cluster_filter(mask_from(values), min_pixels=5)
    assert not result.values[0, 0, 0]
    assert result.values[0, 5:8, 5:8].all()


def test_linearity_separates_lines_from_blobs():
    line = np.zeros((20, 20), dtype=bool)
    np.fill_diagonal(line, True)
    blob = np.zeros((20, 20), dtype=bool)
    blob[5:12, 5:12] = True
    assert linearity_score(line) > 0.9
    assert linearity_score(blob) < 0.3


def test_scene_guard_suppresses_scene_wide_passes():
    from understory_detect.filters import scene_guard

    values = np.zeros((4, 10, 10))
    values[1] = 1  # every pixel anomalous at t1 — weather, not events
    values[2, 3:5, 3:5] = 1  # small local anomaly at t2 — keep
    guarded, suppressed = scene_guard(mask_from(values), max_fraction=0.10)
    assert len(suppressed) == 1
    assert not guarded.values[1].any()
    assert guarded.values[2, 3:5, 3:5].all()


def test_scene_guard_denominator_uses_valid_mask():
    from understory_detect.filters import scene_guard

    values = np.zeros((1, 10, 10))
    values[0, :2, :] = 1  # 20 anomalous pixels
    # Only 40 pixels are valid forest -> fraction 0.5, not 0.2
    valid = np.zeros((10, 10), dtype=bool)
    valid[:4, :] = True
    valid_da = mask_from(values[:1])[0].copy(data=valid)
    guarded, suppressed = scene_guard(mask_from(values), max_fraction=0.3, valid=valid_da)
    assert len(suppressed) == 1
    assert not guarded.values.any()


def test_bridge_gaps_joins_a_one_pixel_break_in_a_line():
    from understory_detect.filters import bridge_gaps, label_components

    values = np.zeros((1, 9, 9), dtype=bool)
    values[0, 4, 0:4] = True
    values[0, 4, 5:9] = True  # one-pixel hole at x=4
    bridged = bridge_gaps(mask_from(values), 1)
    _, n = label_components(bridged.values[0])
    assert n == 1


def test_bridge_gaps_radius_zero_is_identity_and_never_removes_pixels():
    from understory_detect.filters import bridge_gaps

    values = np.zeros((2, 9, 9), dtype=bool)
    values[:, 2:5, 2:5] = True
    values[1, 8, 8] = True
    mask = mask_from(values)
    assert bridge_gaps(mask, 0) is mask
    bridged = bridge_gaps(mask, 1).values
    assert np.array_equal(bridged & values, values)
    # An isolated blob is closed, not dilated: no growth beyond its extent.
    assert bridged[0].sum() == values[0].sum()


def test_scene_guard_counts_only_the_pixels_a_pass_scored():
    """A weather pass over most of the area is judged on the pixels it scored."""
    from understory_detect.filters import scene_guard

    values = np.zeros((1, 10, 10))
    values[0, :2, :] = 1
    values[0, 2, :5] = 1  # 25 anomalous pixels
    scored = np.zeros((1, 10, 10), dtype=bool)
    scored[0, :6, :] = True  # the pass scored 60 of 100 pixels
    _, missed = scene_guard(mask_from(values), max_fraction=0.3)
    assert missed == [], "25 of 100 reads as local"
    guarded, suppressed = scene_guard(
        mask_from(values), max_fraction=0.3, scored=mask_from(scored.astype(float))
    )
    assert len(suppressed) == 1 and not guarded.values.any(), "25 of 60 scored is weather"


def test_a_thinly_scored_pass_falls_back_to_the_whole_area():
    """15 anomalous of 20 scored pixels is one clearing at a swath edge, not rain."""
    from understory_detect.filters import scene_guard

    values = np.zeros((1, 10, 10))
    values[0, 0, :5] = 1
    values[0, 1, :10] = 1  # 15 anomalous
    scored = np.zeros((1, 10, 10), dtype=bool)
    scored[0, :2, :] = True  # 20 scored, under half the area
    guarded, suppressed = scene_guard(
        mask_from(values), max_fraction=0.3, scored=mask_from(scored.astype(float))
    )
    assert suppressed == [] and guarded.values.sum() == 15


def test_a_masked_strip_keeps_a_bridged_road_whole_but_out_of_its_area():
    from understory_detect.events import extract_events
    from understory_detect.filters import bridge_gaps, cluster_filter

    values = np.zeros((1, 9, 21), dtype=bool)
    values[0, 4, 0:10] = True
    values[0, 4, 11:21] = True  # a one-pixel river column at x=10
    valid = np.ones((9, 21), dtype=bool)
    valid[:, 10] = False
    candidates = mask_from(values).where(xr.DataArray(valid, dims=("y", "x")), other=False)
    bridged = bridge_gaps(candidates, 1)
    clustered = cluster_filter(bridged, 15)  # each half alone (10 px) would be dropped
    depth = xr.full_like(clustered, 5.0, dtype=float)
    events = extract_events(clustered, depth, id_prefix="t", valid=valid)
    unmasked = extract_events(clustered, depth, id_prefix="t")
    assert len(events) == 1
    assert events[0]["area_ha"] < unmasked[0]["area_ha"]
