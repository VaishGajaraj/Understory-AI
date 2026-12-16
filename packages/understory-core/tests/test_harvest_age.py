"""Offline tests for dating clearings from one year of radar; no network."""

from __future__ import annotations

import numpy as np
from understory_core import harvest_age as ha


def test_auc_counts_ties_as_half():
    assert ha.auc(np.array([3.0, 4.0]), np.array([1.0, 2.0])) == 1.0
    assert ha.auc(np.array([1.0]), np.array([1.0])) == 0.5
    assert ha.auc(np.array([0.0]), np.array([1.0, 2.0])) == 0.0


def test_openness_takes_the_larger_rank_and_averages_seasons():
    stable = np.array([[True, True, True, True, False]])
    coherence = {
        "a": np.array([[0.1, 0.2, 0.3, 0.4, 0.9]]),
        "b": np.array([[0.1, 0.2, 0.3, 0.4, np.nan]]),
    }
    vh = {
        "a": np.array([[-10.0, -11.0, -12.0, -13.0, -10.0]]),
        "b": np.array([[-10.0, -11.0, -12.0, -13.0, -20.0]]),
    }
    score = ha.openness(coherence, vh, stable)
    # Last cell: season a coherence rank 1.0; season b VH darker than all stable.
    assert score[0, 4] == 1.0
    assert np.all(score[0, :4] <= 1.0)


def test_held_out_dating_beats_the_median_when_the_data_track_age():
    rng = np.random.default_rng(0)
    year = rng.integers(2001, 2020, 2000).astype(float)
    score = (year - 2000) / 20 + rng.normal(0, 0.02, year.size)
    x = np.column_stack([score, rng.normal(0, 1, year.size)])
    west = np.arange(year.size) % 2 == 0
    out = ha.held_out_dating(score, x, year, west)
    assert out is not None
    for name in ("openness tenths", "straight-line fit"):
        dated = out[name]
        assert dated["median error, years"] < dated["median error dating at the west median, years"]
        assert dated["within 3 years"] > 0.9
        assert dated["recent vs old, AUC"] > 0.95
