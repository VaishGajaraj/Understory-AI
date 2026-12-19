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
    threshold, share = calibrate(neg, 0.01)
    assert point["threshold"] == pytest.approx(threshold)
    strict = float((pos > threshold).mean())
    tied = float((pos == threshold).mean())
    assert tied > 0.005  # the check below only bites if clearings tie too
    assert point["recall"] == pytest.approx(strict + share * tied, abs=1e-4)
    assert point["recall"] > strict  # tied clearings now count in proportion


def test_weighted_scores_count_ties_like_calibrate():
    """With unit weights the bootstrap scorer matches the shared rule."""
    from understory_core.block_bootstrap import weighted_scores

    rng = np.random.default_rng(2)
    neg = np.sort(np.round(rng.beta(8, 4, 20_000), 2))
    pos = np.round(rng.beta(12, 2, 2_000), 2)
    threshold, share = calibrate(neg, 0.012)
    assert (pos == threshold).mean() > 0.005 and 0 < share < 1
    expected = float((pos > threshold).mean() + share * (pos == threshold).mean())
    _, recall = weighted_scores(pos, np.ones(pos.size), neg, np.ones(neg.size), 0.012)
    assert recall == pytest.approx(expected, abs=1e-9)
    assert recall > float((pos > threshold).mean())


def test_an_empty_reference_is_refused():
    with pytest.raises(ValueError, match="empty"):
        calibrate(np.array([]), 0.01)


def test_flag_draws_tied_cells_to_hold_the_rate_on_a_map():
    """A map is yes/no per cell: the tied share is drawn, seeded, and never NaN."""
    from understory_core.thresholds import flag, tie_draw

    rng = np.random.default_rng(3)
    neg = np.round(rng.beta(8, 4, 200_000), 2)
    threshold, share = calibrate(neg, 0.012)
    assert 0 < share < 1
    flagged = flag(neg, threshold, share)
    assert flagged.mean() == pytest.approx(0.012, abs=0.001)
    assert (flagged == flag(neg, threshold, share)).all()  # same map every run
    assert not flag(np.array([np.nan]), threshold, 1.0).any()
    draw = tie_draw(neg.shape, share)
    assert (flag(neg, threshold, share, draw) == flagged).all()
    assert (flag(neg, threshold, 0.0) == (neg > threshold)).all()
