"""The shared threshold rule: exact in-sample rate, ties counted in proportion."""

from __future__ import annotations

import numpy as np
import pytest
from understory_core.public_coherence import roc_summary
from understory_core.thresholds import calibrate, flagged_share


def test_quantised_scores_run_at_the_stated_rate_not_below_it():
    """Coherence in 0.01 steps: many cells tie at the 1 % threshold."""
    rng = np.random.default_rng(0)
    neg = np.round(rng.beta(8, 4, 50_000), 2)
    threshold, share = calibrate(neg, 0.01)
    assert (neg > threshold).mean() < 0.01  # flagging no ties would under-run
    assert flagged_share(neg, threshold, share) == pytest.approx(0.01)


def test_roc_summary_reports_recall_at_exactly_the_target_rate():
    rng = np.random.default_rng(1)
    neg = np.round(rng.beta(8, 4, 20_000), 2)
    pos = np.round(rng.beta(10, 3, 2_000), 2)
    point = roc_summary(pos, neg, false_alarm_rates=(0.01,))["operating_points"][0]
    assert point["false_alarm_rate"] == pytest.approx(0.01, abs=1e-5)
    threshold = point["threshold"]
    strict = float((pos > threshold).mean())
    assert point["recall"] >= strict  # tied clearings now count in proportion


def test_an_empty_reference_is_refused():
    with pytest.raises(ValueError, match="empty"):
        calibrate(np.array([]), 0.01)
