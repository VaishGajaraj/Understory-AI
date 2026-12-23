from pathlib import Path

import pytest
from understory_core.pilot_report import (
    MIN_CELLS,
    SITE_INFO,
    TABLE_END,
    TABLE_START,
    _pct,
    evidence,
    render_table,
    replace_table,
    site_evidence,
)

ROOT = Path(__file__).resolve().parents[3]
RESULTS = ROOT / "results" / "public-coherence"
DOC = ROOT / "docs" / "PILOT_EUDR.md"


def _results(cells: int, alerts: int = MIN_CELLS, plots: int = MIN_CELLS) -> dict:
    site = "amazon-para"
    return {
        "plot-watch": {
            "sites": [
                {
                    "site": site,
                    "2020 clearing found": 0.3,
                    "alerts on 2020 clearing": 0.8,
                    "standing plots with a wrong flag": {
                        "5 x 5 cells": {"plots": plots, "share with a wrong flag": 0.1}
                    },
                    "found clearing, wait for a clear image": {
                        "alerts": 1000,
                        "share with no clear look by 31 December": 0.2,
                    },
                    "found clearing, wait for a clear image, by season": {
                        "fall": {"alerts": alerts, "share with no clear look by 31 December": 0.5}
                    },
                }
            ]
        },
        "later-clearing": {
            "sites": [
                {
                    "site": site,
                    "rates": [
                        {
                            "false alarm rate": 0.001,
                            "cut 2021, flagged in 2020": 0.5,
                            "first alert season": {"forest cut 2021": {"cells": 0}},
                        },
                        {
                            "false alarm rate": 0.01,
                            "standing forest flagged": 0.013,
                            "cut 2021, flagged in 2020": 0.02,
                            "first alert season": {
                                "forest cut 2021": {"cells": cells, "fall": 0.6}
                            },
                        },
                    ],
                }
            ]
        },
    }


def test_site_evidence_reads_each_file():
    row = site_evidence("amazon-para", _results(MIN_CELLS))
    assert row["EU risk class"] == "standard"
    assert row["2020 clearing found"] == 0.3
    assert row["alerts that are 2020 clearing"] == 0.8
    assert row["standing 25-cell plots with a wrong flag"] == 0.1
    assert row["forest standing at the end of 2020 flagged in 2020"] == 0.013
    assert row["found fall clearing with no clear image by 31 December 2020"] == 0.5
    assert row["forest loss dated 2021 flagged in 2020: first flagged September-November"] == 0.6


def test_small_groups_are_not_reported():
    row = site_evidence("amazon-para", _results(MIN_CELLS - 1))
    assert row["forest loss dated 2021 flagged in 2020: first flagged September-November"] is None
    assert "(–)" in render_table([row])
    few_plots = site_evidence("amazon-para", _results(MIN_CELLS, plots=MIN_CELLS - 1))
    assert few_plots["standing 25-cell plots with a wrong flag"] is None


def test_missing_site_raises():
    with pytest.raises(KeyError):
        site_evidence("sumatra-riau", _results(MIN_CELLS))


def test_percent_format():
    assert [_pct(v) for v in (None, 0, 0.0004, 0.023, 0.47)] == [
        "–",
        "0 %",
        "<0.1 %",
        "2.3 %",
        "47 %",
    ]


def test_replace_table_keeps_the_rest():
    doc = f"a\n{TABLE_START}\nold\n{TABLE_END}\nb\n"
    assert replace_table(doc, "new") == f"a\n{TABLE_START}\nnew\n{TABLE_END}\nb\n"


def test_every_site_has_a_risk_class():
    assert {risk for _, _, risk in SITE_INFO.values()} <= {"low", "standard", "high"}


def test_report_matches_the_committed_results():
    data = evidence(RESULTS)
    assert [r["EU risk class"] for r in data["sites"]][:7] == ["standard"] * 7
    doc = DOC.read_text()
    assert replace_table(doc, render_table(data["sites"])) == doc


def test_2021_columns_use_the_one_percent_rate_whatever_the_order():
    row = site_evidence("amazon-para", _results(MIN_CELLS))
    assert row["forest loss dated 2021 flagged in 2020"] == 0.02


def test_wait_share_from_too_few_alerts_is_not_reported():
    row = site_evidence("amazon-para", _results(MIN_CELLS, alerts=MIN_CELLS - 1))
    assert row["found fall clearing with no clear image by 31 December 2020"] is None
    assert row["found clearing with no clear image by 31 December 2020"] == 0.2


def test_no_alerts_or_unreadable_site_gives_blanks_not_errors():
    results = _results(MIN_CELLS)
    results["plot-watch"]["sites"][0]["found clearing, wait for a clear image, by season"][
        "fall"
    ] = {"alerts": 0}
    results["plot-watch"]["sites"][0] = {"site": "amazon-para", "status": "no-vh-fall"}
    row = site_evidence("amazon-para", results)
    assert row["found fall clearing with no clear image by 31 December 2020"] is None
    assert row["2020 clearing found"] is None
    render_table([row])


def test_percent_rounds_before_choosing_the_format():
    assert _pct(0.0996) == "10 %"
    assert _pct(0.0994) == "9.9 %"


def test_a_share_just_short_of_all_does_not_print_as_100():
    assert _pct(0.9996) == ">99 %"
    assert _pct(1.0) == "100 %"
    assert _pct(0.99) == "99 %"
