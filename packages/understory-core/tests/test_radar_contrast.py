import numpy as np
from understory_core.radar_contrast import (
    MIN_CELLS,
    best,
    check_prediction,
    mean_rank,
    render_table,
    spread,
)


def test_mean_rank_is_half_for_the_same_distribution_and_needs_enough_cells():
    ref = np.arange(1000, dtype=float)
    assert mean_rank(ref, ref) == 0.5
    assert mean_rank(ref, np.full(MIN_CELLS, 2000.0)) == 1.0
    assert mean_rank(ref, np.full(MIN_CELLS - 1, 2000.0)) is None


def test_spread_ignores_nan_and_handles_empty():
    out = spread(np.array([1.0, 2.0, 3.0, 4.0, 5.0, np.nan]))
    assert out == {"median": 3.0, "iqr": 2.0}
    assert spread(np.array([np.nan])) == {"median": None, "iqr": None}


def _row(site, coh, drop, forest_drop):
    def season(c, d):
        return {
            "coherence": {
                "large clearings, mean rank": c,
                "lone cells, mean rank": 0.6,
                "stable forest": {"median": 0.3, "iqr": 0.1},
            },
            "vh-drop": {
                "large clearings, mean rank": d,
                "lone cells, mean rank": 0.6,
                "stable forest": {"median": forest_drop, "iqr": 1.0},
            },
        }

    return {
        "site": site,
        "seasons with large below lone": 2,
        "large patches, median best-season rank": {
            "coherence": {"found": 0.9, "missed": 0.6},
            "vh-drop": {"found": 0.8, "missed": 0.5},
        },
        "seasons": {
            "spring": season(coh, drop),
            "summer": season(coh - 0.1, drop - 0.1),
            "fall": season(None, None),
        },
    }


def test_best_and_prediction_and_table():
    peten = _row("guatemala-peten", 0.7, 0.6, 1.5)
    mosq = _row("honduras-moskitia", 0.9, 0.8, 0.5)
    assert best(peten, "coherence") == 0.7
    out = check_prediction([peten, mosq])
    assert [x["held"] for x in out["(a)"]] == [True, True]
    assert out["(b)"]["held"] is True
    assert [x["held"] for x in out["(c)"]] == [True, True]
    table = render_table([peten, mosq])
    assert (
        "| Petén, Guatemala | 0.70 / 0.60 | 0.60 / 0.60 | 2 of 6 | 0.90 / 0.60 | 1.50 (1.00) |"
        in table
    )


def test_committed_doc_table_matches_committed_results():
    import json
    from pathlib import Path

    from understory_core.radar_contrast import TABLE_END, TABLE_START

    root = Path(__file__).resolve().parents[3]
    rows = json.loads((root / "results/public-coherence/radar-contrast.json").read_text())["sites"]
    doc = (root / "docs/CLEARING_PATCHES.md").read_text()
    inside = doc[doc.index(TABLE_START) + len(TABLE_START) : doc.index(TABLE_END)].strip()
    assert inside == render_table(rows)
