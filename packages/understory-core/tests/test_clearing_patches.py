import numpy as np
from understory_core.clearing_patches import (
    check_prediction,
    distance_name,
    patch_table,
    patches,
    size_name,
    summarize,
)


def test_patches_join_diagonal_neighbours():
    cleared = np.array(
        [
            [1, 0, 0, 0],
            [0, 1, 0, 1],
            [0, 0, 0, 1],
        ],
        bool,
    )
    labels, n = patches(cleared)
    assert n == 2
    assert labels[0, 0] == labels[1, 1]


def test_patch_table_takes_earliest_season_and_nearest_distance():
    labels = np.array([[1, 1, 0, 2]])
    first = np.array([[2, 1, 0, -1]])
    distance = np.array([[5.0, 3.0, 0.0, 12.0]])
    table = patch_table(labels, 2, first, distance)
    assert table["size"].tolist() == [2, 1]
    assert table["season"].tolist() == [1, -1]
    assert table["distance"].tolist() == [3.0, 12.0]


def test_summarize_bands():
    table = {
        "size": np.array([1, 1, 25, 30]),
        "season": np.array([-1, 0, 1, 1], dtype=np.int8),
        "distance": np.array([0.0, 4.0, 1.0, 20.0]),
    }
    out = summarize(table)
    assert out["cleared cells"] == 57
    assert out["by size"][size_name(1, 1)] == {
        "patches": 2,
        "share found": 0.5,
        "share of cleared cells": round(2 / 57, 4),
    }
    by_d = out["20+ cell patches by distance to 2001-2019 loss"]
    assert by_d[distance_name(0, 2)] == {"patches": 1, "share found": 1.0}
    assert by_d[distance_name(10, None)] == {"patches": 1, "share found": 1.0}
    assert by_d[distance_name(2, 10)] == {"patches": 0}
    assert out["20+ cell patches, first season flagged"]["summer"] == 1.0


def test_band_names():
    assert size_name(1, 1) == "1 cell"
    assert size_name(2, 4) == "2-4 cells"
    assert size_name(20, None) == "20+ cells"
    assert distance_name(0, 2) == "0-2 cells"
    assert distance_name(2, 10) == "3-10 cells"
    assert distance_name(10, None) == "over 10 cells"


def test_check_prediction_scores_each_part():
    def row(site, big_found, single_found, near, far, summer):
        return {
            "site": site,
            "by size": {
                "1 cell": {"patches": 50, "share found": single_found},
                "20+ cells": {"patches": 12, "share found": big_found},
            },
            "20+ cell patches by distance to 2001-2019 loss": {
                "0-2 cells": {"patches": 6, "share found": near},
                "3-10 cells": {"patches": 0},
                "over 10 cells": {"patches": 6, "share found": far},
            },
            "20+ cell patches, first season flagged": {
                "found patches": 5,
                "spring": 0.2,
                "summer": summer,
                "fall": 0.2,
            },
        }

    out = check_prediction(
        [row("guatemala-peten", 0.6, 0.2, 0.5, 0.6, 0.6), row("amazon-para", 0.3, 0.2, 0, 0, 0)]
    )
    assert out["(a)"] == [
        {"site": "guatemala-peten", "held": True},
        {"site": "amazon-para", "held": False},
    ]
    assert out["(b)"] == [{"site": "guatemala-peten", "held": True}]
    assert out["(c)"] == [{"site": "guatemala-peten", "held": True}]


def test_committed_doc_table_matches_committed_results():
    import json
    from pathlib import Path

    from understory_core.clearing_patches import TABLE_END, TABLE_START, render_table

    root = Path(__file__).resolve().parents[3]
    rows = json.loads((root / "results/public-coherence/clearing-patches.json").read_text())[
        "sites"
    ]
    doc = (root / "docs/CLEARING_PATCHES.md").read_text()
    inside = doc[doc.index(TABLE_START) + len(TABLE_START) : doc.index(TABLE_END)].strip()
    assert inside == render_table(rows)
