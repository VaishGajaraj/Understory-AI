"""Offline tests for clearing persistence; no network."""

from __future__ import annotations

import numpy as np
from understory_core import clearing_persistence as cp


def test_year_masks_keep_cells_cleared_in_one_year_only():
    forest = np.ones((1, 4), bool)
    by_year = {
        2005: np.array([[0.8, 0.8, 0.3, 0.0]], np.float32),
        2015: np.array([[0.0, 0.5, 0.0, 0.0]], np.float32),
    }
    loss_any = by_year[2005] + by_year[2015]
    masks = cp.year_masks(forest, loss_any, by_year)
    assert masks[2005].tolist() == [[True, False, False, False]]  # cell 2 also lost in 2015
    assert masks[2015].tolist() == [[False, False, False, False]]


def test_open_by_year_and_cohorts_weight_by_cells():
    shape = (30, 30)
    early = np.zeros(shape, bool)
    early[:10] = True
    valid = np.ones(shape, bool)
    a = np.zeros(shape, bool)
    a[:10] = True  # 300 cells, all open
    b = np.zeros(shape, bool)
    b[10:20] = True  # 300 cells, none open
    tiny = np.zeros(shape, bool)
    tiny[25, :5] = True
    by_year = cp.open_by_year(early, {2016: a, 2017: b, 2012: tiny}, valid)
    assert by_year == {2016: [300, 1.0], 2017: [300, 0.0]}
    assert cp.cohorts(by_year) == {"2016-2018": 0.5}
