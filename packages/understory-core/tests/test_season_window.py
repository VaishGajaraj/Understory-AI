import numpy as np
from understory_core.season_window import MIN_LOOKS, month_shares, pick_months


def _looks(bare_alert, bare_quiet):
    """Two cells (one alerted, one not) with MIN_LOOKS land looks a month."""
    bare = np.zeros((12, 2), np.int32)
    veg = np.zeros((12, 2), np.int32)
    for m in range(12):
        bare[m] = [round(bare_alert[m] * MIN_LOOKS), round(bare_quiet[m] * MIN_LOOKS)]
        veg[m] = MIN_LOOKS - bare[m]
    return bare, veg


def test_month_shares_skip_months_with_too_few_looks():
    bare = np.zeros((12, 1), np.int32)
    veg = np.zeros((12, 1), np.int32)
    bare[0], veg[0] = MIN_LOOKS // 2, MIN_LOOKS // 2
    bare[1] = 1
    shares = month_shares(bare, veg, np.ones(1, bool))
    assert shares[0] == 0.5 and shares[1] is None and shares[2] is None


def test_pick_months_keeps_quiet_months_with_contrast():
    alert = [0.6] * 12
    quiet = [0.0] * 12
    quiet[0] = 0.5  # winter: untouched forest reads bare
    alert[5] = 0.1  # wet season: alerts read green
    bare, veg = _looks(alert, quiet)
    kept, noise, contrast = pick_months(bare, veg, np.array([True, False]), np.array([True, True]))
    assert kept == [1, 2, 3, 4, 6, 7, 8, 9, 10, 11]
    c = contrast[5]
    assert noise[0] == 0.5 and c is not None and round(c, 2) == 0.1


def test_pick_months_falls_back_to_every_month():
    bare, veg = _looks([0.1] * 12, [0.0] * 12)
    kept, _, _ = pick_months(bare, veg, np.array([True, False]), np.array([True, True]))
    assert kept == list(range(12))
