"""Offline tests for the cell-size ceiling; no network."""

from __future__ import annotations

import numpy as np
from understory_core import cell_size as cs


def test_block_share_drops_ragged_edges():
    lost = np.zeros((5, 5), bool)
    lost[0:2, 0:2] = True
    share = cs.block_share(lost, 2)
    assert share.shape == (2, 2)
    assert share.tolist() == [[1.0, 0.0], [0.0, 0.0]]


def test_loss_in_full_cells_counts_area_not_cells():
    lost = np.zeros((4, 4), bool)
    lost[0:2, 0:2] = True  # one fully lost 2x2 cell: 4 pixels
    lost[2, 2] = True  # one pixel alone in its cell: 1 pixel
    out = cs.loss_in_full_cells(lost, 2)
    assert out == {"at least half lost": 0.8, "at least three quarters lost": 0.8}
    # at 4x4 the whole grid is one cell, 5 of 16 lost
    assert cs.loss_in_full_cells(lost, 4) == {
        "at least half lost": 0.0,
        "at least three quarters lost": 0.0,
    }


def test_no_loss_gives_no_share():
    assert cs.loss_in_full_cells(np.zeros((4, 4), bool), 2)["at least half lost"] is None
