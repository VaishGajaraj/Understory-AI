"""Offline tests for the winter radar forest mask; no network."""

from __future__ import annotations

import numpy as np
from understory_core import radar_forest_mask as rm


def test_open_looking_cells_score_highest_and_are_dropped_first():
    vh = np.array([-20.0, -12.0, -11.0, -10.0, -9.0])
    coherence = np.array([0.8, 0.3, 0.25, 0.2, 0.1])
    forest = np.array([True, True, True, True, True])
    score = rm.openness(vh, coherence, forest)
    assert np.argmax(score) == 0
    assert np.argmin(score) == 4
    kept = rm.drop_most_open(score, forest, 0.2)
    assert kept.tolist() == [False, True, True, True, True]


def test_cells_outside_forest_get_no_score():
    forest = np.array([True, False, True])
    score = rm.openness(np.array([-15.0, -5.0, -10.0]), np.array([0.5, 0.9, 0.2]), forest)
    assert np.isnan(score[1])
    assert rm.drop_most_open(score, forest, 0.4)[1] == np.False_
