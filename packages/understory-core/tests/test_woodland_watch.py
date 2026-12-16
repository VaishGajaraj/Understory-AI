"""Code checks for the woodland watch's masks and scoring (not findings)."""

from __future__ import annotations

import numpy as np
from understory_core.woodland_watch import MIN_CELLS, band_masks, scored


def test_band_masks_split_canopy_and_loss_history() -> None:
    treecover = np.array([80.0, 80.0, 50.0, 50.0, 20.0, 50.0])
    loss = {
        "prior": np.array([0.0, 0.0, 0.0, 0.0, 0.0, 0.2]),
        "2020": np.array([0.0, 0.8, 0.0, 0.6, 0.9, 0.0]),
        "any": np.array([0.0, 0.8, 0.0, 0.6, 0.9, 0.2]),
        "other": np.array([0.0, 0.0, 0.0, 0.0, 0.0, 0.2]),
    }
    ok = np.ones(6, bool)
    bands = band_masks(treecover, loss, ok)
    assert bands["forest"]["stable"].tolist() == [True, False, False, False, False, False]
    assert bands["forest"]["cleared"].tolist() == [False, True, False, False, False, False]
    assert bands["woodland"]["stable"].tolist() == [False, False, True, False, False, False]
    assert bands["woodland"]["cleared"].tolist() == [False, False, False, True, False, False]
    # Too little canopy, or loss before 2020, leaves a cell unwatched.
    assert not bands["woodland"]["watched"][4]
    assert not bands["woodland"]["watched"][5]


def test_scored_reports_recall_only_with_enough_clearings() -> None:
    n = MIN_CELLS + 10
    stable = np.zeros(2 * n, bool)
    stable[:n] = True
    cleared = ~stable
    flagged = np.zeros(2 * n, bool)
    flagged[n : n + 30] = True
    flagged[0] = True
    band = {"stable": stable, "cleared": cleared}
    out = scored(flagged, band)
    assert out["cleared cells"] == n
    assert out["2020 clearings found"] == round(30 / n, 4)
    assert out["false alarms on stable cells"] == round(1 / n, 4)
    few = {"stable": stable, "cleared": cleared & (np.arange(2 * n) < n + 5)}
    assert "2020 clearings found" not in scored(flagged, few)
