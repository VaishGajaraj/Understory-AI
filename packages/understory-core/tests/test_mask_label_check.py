"""Offline tests for the labelled check on the winter mask; no network."""

from __future__ import annotations

import numpy as np
from understory_core import mask_label_check as mc


def test_right_call_has_a_dead_band():
    assert mc.right_call(0.02) == "mask"
    assert mc.right_call(-0.02) == "no mask"
    assert mc.right_call(0.001) == "either"


def test_a_clear_loss_is_called_right_with_enough_labels():
    found_all = np.ones(1000, bool)
    found_masked = np.ones(1000, bool)
    found_masked[:300] = False  # the mask hides 30 % of the clearings
    out = mc.call_accuracy(found_all, found_masked, counts=(10, 200), draws=50)
    assert out["right call"] == "no mask"
    assert out["200 clearings"] == 1.0
    assert out["10 clearings"] >= 0.9


def test_either_counts_as_right():
    found = np.zeros(100, bool)
    out = mc.call_accuracy(found, found, counts=(10,), draws=5)
    assert out["right call"] == "either" and out["10 clearings"] == 1.0
