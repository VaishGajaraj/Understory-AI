import numpy as np
from understory_core.false_alarm_looks import MIN_CELLS, group_shares, groups, reads_open


def test_reads_open_needs_two_looks_and_half_bare():
    bare = np.zeros((12, 4), np.uint8)
    veg = np.zeros((12, 4), np.uint8)
    bare[2, 0], veg[3, 0] = 1, 1  # one each: open
    bare[2, 1] = 1  # a single look: too few
    bare[2, 2], veg[3, 2], veg[4, 2] = 1, 1, 1  # mostly vegetation
    bare[9, 3], bare[2, 3] = 1, 1  # one bare look outside the months
    assert reads_open(bare, veg, [2, 3, 4]).tolist() == [True, False, False, False]
    assert reads_open(bare, veg, []).tolist() == [False] * 4


def test_groups_split_false_alarms_by_worldcover():
    alerts = np.array([True, True, True, False])
    cleared = np.array([False, False, True, False])
    stable = np.array([True, True, False, True])
    tree = np.array([True, False, True, True])
    g = groups(alerts, cleared, stable, tree)
    assert g["false alarms, WorldCover tree cover"].tolist() == [True, False, False, False]
    assert g["false alarms, WorldCover not tree cover"].tolist() == [False, True, False, False]
    assert g["found clearings"].tolist() == [False, False, True, False]
    assert g["standing forest, no alert"].tolist() == [False, False, False, True]


def test_group_shares_and_small_groups():
    n = MIN_CELLS
    mask = np.ones(n, bool)
    open_2020 = np.zeros(n, bool)
    open_2020[:3] = True
    out = group_shares(mask, open_2020, np.full(n, 1), np.full(n, 3))
    assert out == {
        "cells": n,
        "read open in 2020": round(3 / n, 4),
        "2021 looks not vegetated": 0.25,
    }
    small = np.zeros(n, bool)
    small[:4] = True
    assert group_shares(small, open_2020, np.zeros(n), np.zeros(n)) == {"cells": 4}


def test_no_quiet_month_reads_as_unknown_not_zero():
    import numpy as np
    from understory_core.false_alarm_looks import group_shares

    mask = np.ones(100, bool)
    later = np.zeros(100)
    out = group_shares(mask, None, later, later)
    assert out["read open in 2020"] is None
