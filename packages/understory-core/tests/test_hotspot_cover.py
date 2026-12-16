"""Offline tests for land cover under false-alarm hotspots; no network."""

from __future__ import annotations

import numpy as np
from understory_core import hotspot_cover as hc


def test_hotspot_cells_cover_the_busiest_blocks_holding_half():
    stable = np.ones((44, 44), bool)
    alarms = np.zeros_like(stable)
    alarms[:11, :11] = True  # 121 alarms in one block
    alarms[30, 30] = alarms[40, 5] = True  # two strays
    hot = hc.hotspot_cells(alarms, stable)
    assert hot[:11, :11].all()
    assert hot.sum() == 121


def test_hotspot_cells_with_no_alarms_is_empty():
    stable = np.ones((22, 22), bool)
    assert not hc.hotspot_cells(np.zeros_like(stable), stable).any()


def test_describe_reports_cover_and_closeness_to_loss():
    cells = np.ones((2, 2), bool)
    cover = np.array([[10, 90], [10, 10]])
    distance = np.array([[1.0, 5.0], [2.0, 9.0]])
    out = hc.describe(cells, cover, distance, {10: "tree-cover", 90: "herbaceous-wetland"})
    assert out["cells"] == 4
    assert out["not tree cover"] == 0.25
    assert out["worldcover"] == {"tree-cover": 0.75, "herbaceous-wetland": 0.25}
    assert out["within 2 cells of loss"] == 0.5
