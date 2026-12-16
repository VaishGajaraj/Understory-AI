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
