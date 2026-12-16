import numpy as np
from understory_core.optical_wait import months_to_clear, summarize


def test_months_to_clear_counts_from_the_end_of_the_alert_season():
    clear = np.zeros((12, 4), np.uint8)
    clear[5, 0] = 1  # June, the month after spring ends
    clear[10, 1] = clear[9, 1] = 1  # October: two months after summer
    clear[10, 2] = 1  # November is fall's own last month, so it does not count
    first = np.array([0, 1, 2, -1], np.int8)
    assert months_to_clear(first, clear).tolist() == [1, 2, -1, -1]


def test_summarize_reports_shares_of_alerts():
    wait = np.array([1, 2, -1, 1])
    first = np.array([0, 1, 2, -1])
    s = summarize(wait, first, np.ones(4, bool))
    assert s["alerts"] == 3
    assert s["share clear in the first month after the season"] == round(1 / 3, 4)
    assert s["share with no clear look by 31 December"] == round(1 / 3, 4)
