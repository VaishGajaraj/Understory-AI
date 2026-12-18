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


def _results(cells: int) -> dict:
    site = "amazon-para"
    return {
        "confirm-watch": {
            "sites": [
                {
                    "site": site,
                    "all alerts": {
                        "2020 clearings found": 0.3,
                        "false alarms on stable forest": 0.002,
                    },
                }
            ]
        },
        "hidden-alerts": {"sites": [{"site": site, "all alerts": {"share on 2020 clearing": 0.8}}]},
        "optical-wait": {
            "sites": [
                {
                    "site": site,
                    "alerts on 2020 clearing": {"share with no clear look by 31 December": 0.2},
                    "alerts on 2020 clearing, by season": {
                        "fall": {"share with no clear look by 31 December": 0.5}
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
                            "cut 2021, flagged in 2020": 0.02,
                            "first alert season": {
                                "forest cut 2021": {"cells": cells, "fall": 0.6}
                            },
                        }
                    ],
                }
            ]
        },
        "false-alarm-looks": {"sites": [{"site": site, "false alarms reading open in 2020": 0.01}]},
    }


def test_site_evidence_reads_each_file():
    row = site_evidence("amazon-para", _results(MIN_CELLS))
    assert row["EU risk class"] == "standard"
    assert row["2020 clearing found"] == 0.3
    assert row["found fall clearing with no clear image by 31 December 2020"] == 0.5
    assert row["forest loss dated 2021 flagged in 2020: first flagged September-November"] == 0.6


def test_small_groups_are_not_reported():
    row = site_evidence("amazon-para", _results(MIN_CELLS - 1))
    assert row["forest loss dated 2021 flagged in 2020: first flagged September-November"] is None
    assert "(–)" in render_table([row])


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
