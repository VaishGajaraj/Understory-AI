import numpy as np
from understory_core.clearing_timing import (
    NO_WINTER_LOOK,
    check_prediction,
    first_bare_month,
    patch_first_bare,
    period_shares,
    render_table,
)


def test_first_bare_month_needs_bare_that_stays():
    vegetated = np.zeros((12, 1, 4), np.uint8)
    bare = np.zeros((12, 1, 4), np.uint8)
    bare[1, 0, 0] = 1  # February bare, nothing after: counts
    bare[3, 0, 1], vegetated[3, 0, 1] = 1, 2  # April mostly green: not bare
    bare[6, 0, 1], vegetated[6, 0, 1] = 2, 2  # July, a tie counts as bare
    bare[0, 0, 2] = 1  # one stray January look, then green all year
    vegetated[2:12, 0, 2] = 1
    bare[0, 0, 3] = 1  # January bare, one green month, then bare: stays (2 of 3)
    vegetated[4, 0, 3] = 1
    bare[[5, 8], 0, 3] = 1
    assert first_bare_month(vegetated, bare).tolist() == [[1, 6, -1, 0]]


def test_patch_median_uses_watched_cells_and_rounds():
    labels = np.array([[1, 1, 1, 1, 2, 2, 2, 2, 2]])
    first = np.array([[1, 2, 0, 0, -1, -1, -1, -1, 4]])
    watched = np.array([[True, True, False, False, True, True, True, True, True]])
    # patch 1: watched months 1 and 2, median 1.5 rounds to 2; patch 2: 1 of 5 bare
    assert patch_first_bare(labels, 2, first, watched).tolist() == [2, -1]


def test_patch_without_clear_winter_look_is_set_apart():
    labels = np.array([[1, 1, 1]])
    first = np.array([[4, 4, 4]])
    watched = np.ones((1, 3), bool)
    winter = np.array([[True, False, False]])
    assert patch_first_bare(labels, 1, first, watched, winter).tolist() == [NO_WINTER_LOOK]


def test_period_shares_hide_small_groups():
    assert period_shares(np.array([0, 1, 2])) == {"patches": 3}
    out = period_shares(np.array([0, 1, 2, 3, 4, 6, 9, 11, -1, -2]))
    assert out["January-February"] == 0.2
    assert out["March-May"] == 0.3
    assert out["never seen bare"] == 0.1
    assert out["no clear winter look"] == 0.1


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
            "no clear winter look": 0.0,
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
    assert out["(b)"] == [{"site": "amazon-para", "held": True, "tropical": True}]
    both_zero = check_prediction([_row("guatemala-peten", 0.0, 0.0, 0.0)], [])
    assert both_zero["(a)"][0]["held"] is None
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
