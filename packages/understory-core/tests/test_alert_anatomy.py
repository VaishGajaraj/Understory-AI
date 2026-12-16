"""Offline tests for where whole-site alerts land; no network."""

from __future__ import annotations

import numpy as np
from understory_core import alert_anatomy as aa
from understory_core.public_coherence import CLEARING, STABLE


def _row(*values: float) -> np.ndarray:
    return np.array([values], np.float32)


def test_categorize_puts_each_cell_in_one_place():
    # Cells: 2020 clearing, partial 2020 loss, stable forest, old clearing,
    # cut later, mixed forest loss, and three cells never forest.
    hansen = {
        "treecover2000": _row(90, 90, 90, 90, 90, 90, 20, 20, 20),
        "cut-during-2020": _row(0.8, 0.3, 0, 0, 0, 0, 0, 0, 0),
        "loss-any": _row(0.8, 0.3, 0, 0.7, 0.6, 0.6, 0, 0, 0),
    }
    shares = {
        "2001-2019": _row(0, 0, 0, 0.7, 0, 0.3, 0, 0, 0),
        "2021-2023": _row(0, 0, 0, 0, 0.6, 0.3, 0, 0, 0),
    }
    masks = {
        CLEARING: np.array([[1, 0, 0, 0, 0, 0, 0, 0, 0]], bool),
        STABLE: np.array([[0, 0, 1, 0, 0, 0, 0, 0, 0]], bool),
    }
    cover = np.array([[10, 10, 10, 30, 10, 10, 10, 40, 80]], np.uint8)
    parts = aa.categorize(hansen, masks, shares, cover)
    assert list(parts) == list(aa.CATEGORIES)
    stacked = np.stack([m[0] for m in parts.values()]).astype(int)
    assert stacked.sum(axis=0).tolist() == [1] * 9
    assert [int(np.argmax(stacked[:, i])) for i in range(9)] == list(range(9))


def test_where_alerts_land_shares():
    flagged = np.array([[True, True, False, True]])
    valid = np.array([[True, True, True, False]])
    parts = {
        "2020 clearing": np.array([[True, False, False, False]]),
        "other 2020 loss": np.array([[False, False, False, False]]),
        "stable forest": np.array([[False, True, True, True]]),
    }
    out = aa.where_alerts_land(flagged, parts, valid)
    assert out["alerts"] == 2
    assert out["alerts on 2020 loss"] == 1
    assert out["share of alerts on 2020 loss"] == 0.5
    assert out["by category"]["stable forest"] == {
        "share of alerts": 0.5,
        "share of area": 0.6667,
        "share flagged": 0.5,
    }


def test_forest_mask_drops_old_clearings_and_sparse_cover():
    hansen = {"treecover2000": _row(90, 90, 40, 90)}
    shares = {"2001-2019": _row(0.0, 0.6, 0.0, 0.05)}
    assert aa.forest_mask(hansen, shares).tolist() == [[True, False, False, True]]
