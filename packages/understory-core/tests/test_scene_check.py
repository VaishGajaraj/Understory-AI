import numpy as np
from understory_core.s2_cloud import add_scene
from understory_core.scene_check import MIN_CELLS, bare_share_auc, looks_after, scene_shares


def test_add_scene_counts_vegetation_and_bare_ground_apart():
    veg = np.zeros((12, 1, 4), np.uint8)
    bare = np.zeros((12, 1, 4), np.uint8)
    add_scene(np.array([[4, 5, 9, 0]], np.uint8), 3, veg, bare)
    assert veg[3].tolist() == [[1, 0, 0, 0]] and bare[3].tolist() == [[0, 1, 0, 0]]


def test_looks_after_counts_only_months_after_the_alert_season():
    monthly = np.zeros((12, 3), np.uint8)
    monthly[4, :] = 1  # May, spring's own last month
    monthly[5, :] = 1  # June
    monthly[11, :] = 1  # December
    first = np.array([0, 2, -1], np.int8)
    assert looks_after(first, monthly).tolist() == [2, 1, 0]


def test_scene_shares_ever_and_mostly_bare():
    bare = np.array([0, 1, 2, 0])
    veg = np.array([3, 3, 1, 0])
    s = scene_shares(bare, veg, np.ones(4, bool))
    assert s["cells with a clear look"] == 3
    assert s["share ever not vegetated"] == round(2 / 3, 4)
    assert s["share not vegetated in at least half the looks"] == round(1 / 3, 4)


def test_bare_share_auc_needs_enough_cells():
    n = MIN_CELLS
    bare = np.r_[np.ones(n, int), np.zeros(n, int)]
    veg = np.ones(2 * n, int)
    pos = np.r_[np.ones(n, bool), np.zeros(n, bool)]
    assert bare_share_auc(bare, veg, pos, ~pos) == 1.0
    pos[0] = False
    assert bare_share_auc(bare, veg, pos, ~pos & (np.arange(2 * n) >= n)) is None
