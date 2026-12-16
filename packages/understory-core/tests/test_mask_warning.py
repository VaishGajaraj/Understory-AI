"""Offline tests for the no-label mask warning; no network."""

from __future__ import annotations

import numpy as np
from understory_core import mask_warning as mw


def test_near_flags_reaches_two_cells():
    flags = np.zeros((1, 7), bool)
    flags[0, 3] = True
    assert mw.near_flags(flags)[0].tolist() == [False, True, True, True, True, True, False]
    assert not mw.near_flags(np.zeros((2, 2), bool)).any()


def test_warning_ratio_compares_dropped_with_kept():
    near = np.array([True, True, False, True, False, False, False, False])
    dropped = np.array([True, True, False, False, False, False, False, False])
    kept = ~dropped
    out = mw.warning(dropped, kept, near)
    assert out["dropped cells near an alert"] == 1.0
    assert out["kept forest near an alert"] == round(1 / 6, 4)
    assert out["warning ratio"] == 6.0
