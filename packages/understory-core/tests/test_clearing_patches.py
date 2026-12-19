import numpy as np
import pytest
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


def test_patch_table_counts_watched_and_flagged_cells():
    labels = np.array([[1, 1, 1, 0, 2]])
    first = np.array([[2, 1, -1, 0, -1]])
    watched = np.array([[True, True, False, True, True]])
    distance = np.array([[5.0, 3.0, 0.0, 0.0, 12.0]])
    table = patch_table(labels, 2, first, watched, distance)
    assert table["size"].tolist() == [3, 1]
    assert table["watched"].tolist() == [2, 1]
    assert table["flagged"].tolist() == [2, 0]
    assert table["season"].tolist() == [1, -1]
    assert table["distance"].tolist() == [0.0, 12.0]


def _table(size, watched, flagged, season, distance):
    return {
        "size": np.array(size),
        "watched": np.array(watched),
        "flagged": np.array(flagged),
        "season": np.array(season, dtype=np.int8),
        "distance": np.array(distance, dtype=float),
    }


def test_summarize_bands_and_independence_baseline():
    # two single cells (one flagged), two large patches (each 1 of 20 watched cells flagged)
    table = _table([1, 1, 25, 30], [1, 1, 20, 20], [0, 1, 1, 1], [-1, 0, 1, 1], [0, 4, 1, 20])
    out = summarize(table)
    assert out["cleared cells"] == 57
    assert out["watched cleared cells"] == 42
    rate = 3 / 42
    assert out["share of watched cleared cells flagged"] == round(rate, 4)
    single = out["by size"][size_name(1, 1)]
    assert single["share found"] == 0.5
    assert single["share of watched cells flagged"] == 0.5
    assert single["share found if cells were independent"] == round(rate, 4)
    big = out["by size"][size_name(20, None)]
    assert big["share found"] == 1.0
    assert big["share of watched cells flagged"] == 0.05
    assert big["share found if cells were independent"] == round(1 - (1 - rate) ** 20, 4)
    by_d = out["20+ cell patches by distance to 2001-2019 loss"]
    assert by_d[distance_name(0, 2)]["patches"] == 1
    assert by_d[distance_name(10, None)]["patches"] == 1
    assert by_d[distance_name(2, 10)] == {"patches": 0, "patches the watch covers": 0}
    assert out["20+ cell patches, first season flagged"]["summer"] == 1.0


def test_patches_the_watch_does_not_cover_are_not_counted_as_missed():
    table = _table([20, 20], [0, 20], [0, 0], [-1, -1], [1, 1])
    big = summarize(table)["by size"][size_name(20, None)]
    assert big["patches"] == 2
    assert big["patches the watch covers"] == 1
    assert big["share found"] == 0.0


def test_band_names():
    assert size_name(1, 1) == "1 cell"
    assert size_name(2, 4) == "2-4 cells"
    assert size_name(20, None) == "20+ cells"
    assert distance_name(0, 2) == "up to 2 cells"
    assert distance_name(2, 10) == "over 2 to 10 cells"
    assert distance_name(10, None) == "over 10 cells"


def test_check_prediction_scores_each_part():
    def row(site, big_found, single_found, near, far, summer):
        return {
            "site": site,
            "by size": {
                "1 cell": {
                    "patches": 50,
                    "patches the watch covers": 50,
                    "share found": single_found,
                },
                "20+ cells": {
                    "patches": 12,
                    "patches the watch covers": 12,
                    "share found": big_found,
                },
            },
            "20+ cell patches by distance to 2001-2019 loss": {
                "up to 2 cells": {"patches": 6, "patches the watch covers": 6, "share found": near},
                "over 2 to 10 cells": {"patches": 0, "patches the watch covers": 0},
                "over 10 cells": {"patches": 6, "patches the watch covers": 6, "share found": far},
            },
            "20+ cell patches, first season flagged": {
                "found patches": 12,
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
    assert out["large patches against independent cells (added after review)"] == []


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


def test_check_prediction_skips_groups_the_watch_does_not_cover():
    """Patches the watch never covers have no "share found"; they are not testable."""
    row = {
        "site": "guatemala-peten",
        "by size": {
            "1 cell": {"patches": 50, "patches the watch covers": 50, "share found": 0.2},
            "20+ cells": {"patches": 12, "patches the watch covers": 0},
        },
        "20+ cell patches by distance to 2001-2019 loss": {
            "up to 2 cells": {"patches": 6, "patches the watch covers": 6, "share found": 0.5},
            "over 2 to 10 cells": {"patches": 0, "patches the watch covers": 0},
            "over 10 cells": {"patches": 6, "patches the watch covers": 0},
        },
        "20+ cell patches, first season flagged": {"found patches": 0},
    }
    out = check_prediction([row])
    assert out["(a)"] == [
        {"site": "guatemala-peten", "held": None, "note": "the watch covers none"}
    ]
    assert out["(b)"][0]["held"] is None


def test_a_patch_is_not_its_own_earlier_loss_but_a_neighbour_is():
    from understory_core.clearing_patches import patch_distance

    labels = np.zeros((30, 30), int)
    labels[5:8, 5:8] = 1  # patch 1, with a 7 % sliver of its own
    labels[5:8, 12:15] = 2  # patch 2, 4 cells to the east, with real earlier loss
    prior = np.zeros((30, 30))
    prior[6, 6] = 0.07
    prior[6, 13] = 0.5
    out = patch_distance(labels, 2, prior)
    # Patch 1's own sliver is ignored; its nearest loss is in patch 2.
    assert out[6, 6] == pytest.approx(6.0)  # (6, 7) to (6, 13)
    # Patch 2's own loss is ignored; patch 1's sliver (7 %) is earlier loss for it.
    assert out[6, 13] == pytest.approx(6.0)  # (6, 12) to (6, 6)
    assert np.isinf(out[0, 0]), "cells outside patches are not measured"


def test_a_patch_far_from_any_loss_is_beyond_reach():
    from understory_core.clearing_patches import patch_distance

    labels = np.zeros((40, 40), int)
    labels[2:4, 2:4] = 1
    prior = np.zeros((40, 40))
    prior[35, 35] = 0.9
    assert np.isinf(patch_distance(labels, 1, prior)[2, 2])
