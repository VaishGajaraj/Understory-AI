"""Code checks for the terrain watch's classes and scoring (not findings)."""

from __future__ import annotations

import numpy as np
from understory_core.terrain_watch import MIN_CELLS, class_scores, incidence_classes


def test_incidence_classes_split_by_angle_and_skip_cells_with_no_pass() -> None:
    incidence = np.array([20.0, 30.0, 44.9, 45.0, 60.0, np.nan])
    watched = np.ones(6, bool)
    classes = incidence_classes(incidence, watched)
    assert classes["facing the radar"].tolist() == [True, False, False, False, False, False]
    assert classes["level"].tolist() == [False, True, True, False, False, False]
    assert classes["facing away"].tolist() == [False, False, False, True, True, False]


def test_class_scores_report_recall_only_with_enough_clearings() -> None:
    n = MIN_CELLS
    level = np.zeros(4 * n, bool)
    level[: 2 * n] = True
    away = ~level
    stable = np.zeros(4 * n, bool)
    stable[:n] = True
    stable[2 * n : 3 * n] = True
    cleared = ~stable
    cleared[3 * n + 1 :] = False  # one cleared cell on ground tilted away
    flagged = np.zeros(4 * n, bool)
    flagged[n : n + n // 2] = True
    flagged[2 * n : 2 * n + 5] = True
    out = class_scores(flagged, {"level": level, "facing away": away}, stable, cleared)
    assert out["level"]["share of forest"] == 0.5
    assert out["level"]["2020 clearings found"] == 0.5
    assert out["level"]["false alarms on stable forest"] == 0.0
    assert out["facing away"]["false alarms on stable forest"] == round(5 / n, 4)
    assert "2020 clearings found" not in out["facing away"]
