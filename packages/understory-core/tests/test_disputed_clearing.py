import numpy as np
from understory_core.disputed_clearing import MIN_CELLS, group_shares, groups


def test_groups_split_scene_clearing_by_hansen():
    opt_clear = np.array([True, True, False, False])
    opt_stable = np.array([False, False, True, True])
    h_cleared = np.array([True, False, False, False])
    h_stable = np.array([False, True, True, False])
    g = groups(opt_clear, opt_stable, h_cleared, h_stable)
    assert g["agreed clearing"].tolist() == [True, False, False, False]
    assert g["disputed"].tolist() == [False, True, False, False]
    assert g["agreed stable"].tolist() == [False, False, True, False]


def test_group_shares_counts_alerts_looks_and_cover():
    n = MIN_CELLS
    mask = np.ones(n, bool)
    alerts = np.zeros(n, bool)
    alerts[: n // 3] = True
    bare = np.full(n, 1)
    veg = np.full(n, 3)
    cover = np.full(n, 10)
    cover[0] = 30
    out = group_shares(mask, alerts, bare, veg, cover)
    assert out["cells"] == n
    assert out["alerts"] == n // 3
    assert out["alert rate"] == round((n // 3) / n, 5)
    assert out["2021 looks not vegetated"] == 0.25
    assert out["WorldCover 2020 tree cover"] == round((n - 1) / n, 4)


def test_small_groups_report_only_their_size():
    mask = np.zeros(MIN_CELLS, bool)
    mask[:5] = True
    z = np.zeros(MIN_CELLS)
    assert group_shares(mask, z.astype(bool), z, z, z) == {"cells": 5}
