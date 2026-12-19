import numpy as np
from understory_core.clearing_timing import (
    check_prediction,
    first_bare_month,
    patch_first_bare,
    period_shares,
    render_table,
)


def test_first_bare_month_needs_bare_at_least_as_often_as_green():
    vegetated = np.zeros((12, 1, 3), np.uint8)
    bare = np.zeros((12, 1, 3), np.uint8)
    bare[1, 0, 0] = 1  # February, bare only
    bare[3, 0, 1], vegetated[3, 0, 1] = 1, 2  # April, mostly green: not bare
    bare[6, 0, 1], vegetated[6, 0, 1] = 2, 2  # July, a tie counts as bare
    assert first_bare_month(vegetated, bare).tolist() == [[1, 6, -1]]


def test_patch_median_and_never():
    labels = np.array([[1, 1, 1, 2, 2, 2, 2, 2]])
    first = np.array([[1, 3, 5, -1, -1, -1, -1, 4]])
    # patch 1: median of 1, 3, 5; patch 2: 1 of 5 cells bare, under a quarter
    assert patch_first_bare(labels, 2, first).tolist() == [3, -1]


def test_period_shares_hide_small_groups():
    assert period_shares(np.array([0, 1, 2])) == {"patches": 3}
    out = period_shares(np.array([0, 1, 2, 3, 4, 6, 9, 11, -1, -1]))
    assert out["January-February"] == 0.2
    assert out["March-May"] == 0.3
    assert out["never seen bare"] == 0.2


def _row(site, found_jf, missed_jf, all_jf):
    def group(jf):
        return {
            "patches": 20,
            "January-February": jf,
            "March-May": 0.1,
            "June-August": 0.1,
            "September-November": 0.1,
            "December": 0.0,
            "never seen bare": 0.1,
        }

    return {
        "site": site,
        "found": group(found_jf),
        "missed": group(missed_jf),
        "large patches": group(all_jf),
    }


def test_check_prediction_and_table():
    rows = [
        _row("guatemala-peten", 0.2, 0.5, 0.4),
        _row("sumatra-riau", 0.3, 0.3, 0.3),
        _row("amazon-para", 0.1, 0.1, 0.1),
    ]
    out = check_prediction(rows, ["amazon-para"])
    assert out["(a)"][0]["held"] is True
    assert out["(a)"][1]["held"] is False
    assert out["(b)"] == [{"site": "amazon-para", "held": True}]
    table = render_table(rows)
    assert "Petén, Guatemala | 20 / 20 | 20 % / 50 %" in table


def test_committed_doc_table_matches_committed_results():
    import json
    from pathlib import Path

    from understory_core.clearing_timing import TABLE_END, TABLE_START

    root = Path(__file__).resolve().parents[3]
    rows = json.loads((root / "results/public-coherence/clearing-timing.json").read_text())["sites"]
    doc = (root / "docs/CLEARING_PATCHES.md").read_text()
    inside = doc[doc.index(TABLE_START) + len(TABLE_START) : doc.index(TABLE_END)].strip()
    assert inside == render_table(rows)
