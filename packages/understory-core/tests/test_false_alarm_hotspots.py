"""Offline tests for false-alarm crowding; no network."""

from __future__ import annotations

import numpy as np
from understory_core import false_alarm_hotspots as fh


def test_block_sums_drops_ragged_edges():
    mask = np.ones((23, 12), bool)
    sums = fh.block_sums(mask, 11)
    assert sums.shape == (2, 1)
    assert (sums == 121).all()


def test_blocks_for_half_counts_the_busiest_blocks_first():
    assert fh.blocks_for(np.array([10] + [0] * 19)) == 1
    assert fh.blocks_for(np.ones(20)) == 10
    assert fh.blocks_for(np.array([3, 1, 1, 1])) == 1
    assert fh.blocks_for(np.zeros(4)) == 0


def test_crowded_alarms_score_above_random_and_scattered_ones_near_one():
    stable = np.ones((220, 220), bool)
    rng = np.random.default_rng(0)
    crowded = np.zeros_like(stable)
    crowded[:22, :22] = rng.random((22, 22)) < 0.5  # all in four 1 km blocks
    scattered = rng.random(stable.shape) < 0.01
    hot = fh.crowding(crowded, stable, 11, np.random.default_rng(1))
    flat = fh.crowding(scattered, stable, 11, np.random.default_rng(1))
    assert hot["blocks holding half the false alarms"] <= 2
    assert hot["crowding"] > 20
    assert 0.8 < flat["crowding"] < 1.25
    assert hot["blocks"] == 400


def test_blocks_mostly_off_stable_forest_are_dropped():
    stable = np.zeros((22, 22), bool)
    stable[:11, :11] = True
    out = fh.crowding(stable.copy(), stable, 11, np.random.default_rng(0))
    assert out["blocks"] == 1
