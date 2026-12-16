"""Offline tests for the no-label watch on agreed forest; no network."""

from __future__ import annotations

import numpy as np
from understory_core import agreed_forest_watch as aw


def test_scored_counts_clearings_outside_the_agreed_forest_as_missed():
    cleared = np.array([True, True, False, False, False, False])
    stable = ~cleared
    agreed = np.array([True, False, True, True, False, False])
    flagged = np.array([True, False, False, False, True, False])
    out = aw.scored(flagged, stable, cleared, agreed)
    assert out["2020 clearings found"] == 0.5
    assert out["false alarms on stable forest"] == 0.25
    assert out["false alarms on agreed stable forest"] == 0.0
