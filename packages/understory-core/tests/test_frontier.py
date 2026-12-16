"""Offline tests for the frontier coverage curve; no network."""

from __future__ import annotations

import numpy as np
from understory_core import frontier as fr


def test_coverage_curve_counts_clearing_next_to_old_loss():
    shape = (100, 100)
    forest = np.ones(shape, bool)
    prior = np.zeros(shape, dtype=np.float32)
    prior[:, 0] = 1.0  # an old clearing along the left edge
    target = np.zeros(shape, dtype=np.float32)
    target[:, 1] = 0.5  # new clearing right next to it
    target[50, 80] = 0.5  # and one patch deep in the forest
    out = fr.coverage_curve(forest, prior, target, cell_ha=1.0)
    first = out["bands"][0]
    assert first["band_cells"] == 1
    assert abs(first["share_of_clearing"] - 100 / 101) < 1e-3
    assert first["share_of_standing_forest"] < 0.02
    assert first["concentration"] > 40
    assert out["cleared_ha"] == 50.5
    assert out["standing_forest_ha"] == 9900.0


def test_coverage_curve_ignores_non_forest_and_handles_no_clearing():
    shape = (20, 20)
    forest = np.zeros(shape, bool)
    out = fr.coverage_curve(forest, np.zeros(shape), np.ones(shape), cell_ha=1.0)
    assert out["cleared_ha"] == 0.0
    assert out["bands"][0]["share_of_clearing"] is None
    assert out["bands"][0]["concentration"] is None
