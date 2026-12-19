"""Offline tests for thresholds by distance to past loss; no network."""

from __future__ import annotations

import numpy as np
from understory_core import edge_threshold as et


def test_distance_bands_cover_every_cell_once():
    prior = np.zeros((60, 60), dtype=np.float32)
    prior[:, 0] = 1.0
    bands = et.distance_bands(prior)
    assert np.all(sum(b.astype(int) for b in bands) == 1)
    assert np.all(bands[0][:, :3]) and np.all(bands[-1][:, 20:])


def _tile(rng, cleared_near: bool):
    shape = (200, 200)
    x = np.arange(shape[1])[None, :].repeat(shape[0], 0)
    prior = np.zeros(shape, dtype=np.float32)
    prior[:, 0] = 1.0
    near = x <= 2
    # Stable forest next to old clearing is noisier than deep forest.
    layer = rng.normal(0.05, 0.01, shape) + near * rng.normal(0.0, 0.05, shape)
    cleared = np.zeros(shape, bool)
    if cleared_near:
        cleared[::2, 1:3] = True
    else:
        cleared[50:150, 100:104] = True
    layer[cleared] += 0.03
    stable = ~cleared & (prior == 0)
    return layer, stable, cleared, et.distance_bands(prior)


def test_split_thresholds_help_when_clearings_sit_deep_in_the_forest():
    layer, stable, cleared, bands = _tile(np.random.default_rng(0), cleared_near=False)
    out = et.compare_thresholds(layer, stable, cleared, bands)
    assert abs(out["by_distance_false_alarm"] - 0.01) < 1e-6
    assert out["by_distance_recall"] > out["one_threshold_recall"] + 0.03


def test_split_thresholds_hurt_when_clearings_sit_next_to_old_ones():
    layer, stable, cleared, bands = _tile(np.random.default_rng(1), cleared_near=True)
    out = et.compare_thresholds(layer, stable, cleared, bands)
    assert out["bands"][0]["share_of_clearings"] == 1.0
    assert out["by_distance_recall"] < out["one_threshold_recall"]


def test_a_band_with_no_clearings_reports_no_recall_not_zero():
    layer, stable, cleared, bands = _tile(np.random.default_rng(1), cleared_near=False)
    out = et.compare_thresholds(layer, stable, cleared, bands)
    empty = [b for b in out["bands"] if b["cleared_cells"] == 0 and b["band_threshold"] is not None]
    assert empty and all(b["band_recall"] is None for b in empty)


def test_no_loss_in_the_tile_puts_every_cell_beyond_the_bands():
    bands = et.distance_bands(np.zeros((40, 40), dtype=np.float32))
    assert not any(b.any() for b in bands[:-1])
    assert bands[-1].all()


def test_too_little_stable_forest_is_a_status_not_a_crash():
    layer = np.zeros((10, 10))
    stable = np.zeros((10, 10), bool)
    stable[0, :5] = True
    out = et.compare_thresholds(layer, stable, ~stable, et.distance_bands(np.zeros((10, 10))))
    assert out["status"] == "too-few-stable-cells"


def test_a_tile_with_no_clearing_reports_both_recalls_as_null():
    layer, stable, _, bands = _tile(np.random.default_rng(2), cleared_near=False)
    nothing = np.zeros_like(stable)
    out = et.compare_thresholds(layer, stable, nothing, bands)
    assert out["one_threshold_recall"] is None
    assert out["by_distance_recall"] is None


def test_every_band_carries_the_same_keys():
    layer, stable, cleared, bands = _tile(np.random.default_rng(3), cleared_near=True)
    out = et.compare_thresholds(layer, stable, cleared, bands)
    assert all("band_recall" in b and "band_threshold" in b for b in out["bands"])
