"""Offline tests for scoring the watch by loss area; no network."""

from __future__ import annotations

import numpy as np
from understory_core import loss_area as la


def test_area_found_weights_cells_by_share_lost():
    share = np.array([[1.0, 0.3, 0.2, 0.05, 0.0, np.nan]])
    flagged = np.array([[True, False, True, False, True, True]])
    valid = np.ones(share.shape, bool)
    out = la.area_found(share, flagged, valid)
    total = 1.0 + 0.3 + 0.2 + 0.05
    assert out["loss area found"] == round(1.2 / total, 4)
    parts = out["by cell share lost"]
    assert parts["at least half"] == {
        "share of loss area": round(1 / total, 4),
        "share flagged": 1.0,
    }
    assert parts["a quarter to a half"]["share flagged"] == 0.0
    assert parts["a tenth to a quarter"]["share flagged"] == 1.0
    assert parts["under a tenth"]["share of loss area"] == round(0.05 / total, 4)
    assert sum(p["share of loss area"] for p in parts.values()) == 1.0


def test_area_found_with_no_loss():
    out = la.area_found(np.zeros((2, 2)), np.ones((2, 2), bool), np.ones((2, 2), bool))
    assert out["loss area found"] is None
