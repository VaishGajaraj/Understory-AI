"""Code checks for the real-share forecast (not findings)."""

from __future__ import annotations

import numpy as np
from understory_core.precision_forecast import cleared_share, forecast_real_share, labelled_share


def test_forecast_real_share() -> None:
    # 1 % of forest cleared, a third found, 0.4 % false alarms: about 46 % real.
    assert abs(forecast_real_share(1 / 3, 0.004, 0.01) - 0.4566) < 1e-3
    assert forecast_real_share(0.3, 0.0, 0.01) == 1.0
    assert forecast_real_share(0.0, 0.0, 0.0) == 0.0


def test_cleared_share_uses_standing_closed_forest_only() -> None:
    treecover = np.array([80.0, 80.0, 80.0, 80.0, 50.0])
    before = np.array([0.0, 0.0, 0.0, 0.2, 0.0])
    during = np.array([0.6, 0.0, 0.3, 0.6, 0.6])
    # Cell 0 cleared, cell 1 kept, cell 2 partly cut (neither), cell 3 already
    # cut before the year, cell 4 not closed forest.
    assert cleared_share(treecover, before, during, others=before) == 0.5
    assert cleared_share(treecover[3:], before[3:], during[3:], others=before[3:]) is None


def test_labelled_share_drops_cells_lost_again_later_from_both_groups() -> None:
    treecover = np.full(5, 80.0)
    before = np.zeros(5)
    during = np.array([0.6, 0.6, 0.0, 0.0, 0.3])
    later = np.array([0.0, 0.4, 0.0, 0.5, 0.0])
    # Cell 0 cleared in the year only; cell 1 cleared and lost more later
    # (not a label); cell 2 stable; cell 3 lost later (not stable); cell 4
    # partly cut (neither).
    assert labelled_share(treecover, before, during, later=later) == 0.5
    # The forecast rule, which cannot see later loss, counts cells 0 and 1 as
    # cleared and cells 2 and 3 as kept.
    assert cleared_share(treecover, before, during, others=before) == 0.5
    later[0] = 0.2  # now no cell is a clean label clearing
    assert labelled_share(treecover, before, during, later=later) == 0.0
    assert labelled_share(np.zeros(5), before, during, later=later) is None
