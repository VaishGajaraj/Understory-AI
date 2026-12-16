"""Code checks for the real-share forecast (not findings)."""

from __future__ import annotations

import numpy as np
from understory_core.precision_forecast import cleared_share, forecast_real_share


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
