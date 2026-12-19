import numpy as np
from understory_core.patch_cover import (
    MIN_CELLS,
    MIN_PATCHES,
    cell_mean,
    check_prediction,
    median_of,
    patch_means,
    render_table,
)


def test_patch_means_skips_background_and_nan():
    labels = np.array([[1, 1, 0], [2, 2, 2]])
    values = np.array([[1.0, 0.0, 9.0], [np.nan, 0.5, 1.0]])
    out = patch_means(labels, 2, values)
    assert np.isnan(out[0])
    assert out[1] == 0.5
    assert out[2] == 0.75


def test_patch_means_is_nan_for_a_label_with_no_values():
    labels = np.array([[1, 2]])
    out = patch_means(labels, 2, np.array([[1.0, np.nan]]))
    assert out[1] == 1.0
    assert np.isnan(out[2])


def test_medians_and_means_need_enough_values():
    assert median_of(np.arange(MIN_PATCHES, dtype=float)) == (MIN_PATCHES - 1) / 2
    assert median_of(np.arange(MIN_PATCHES - 1, dtype=float)) is None
    assert median_of(np.array([np.nan] * 20)) is None
    mask = np.ones(MIN_CELLS, bool)
    assert cell_mean(np.ones(MIN_CELLS), mask) == 1.0
    assert cell_mean(np.ones(MIN_CELLS), mask & (np.arange(MIN_CELLS) > 0)) is None


def _row(site, found, missed, loss_found, loss_missed, cells):
    def measure(f, m, c=None):
        return {
            "found patches, median": f,
            "missed patches, median": m,
            "large-patch cells, mean": c,
            "lone cells, mean": 0.5,
        }

    return {
        "site": site,
        "found large patches": 30,
        "missed large patches": 25,
        "tree cover 2021": measure(found, missed, cells),
        "2020 loss share": measure(loss_found, loss_missed),
        "2000 tree cover": measure(90.0, 85.0),
    }


def test_prediction_and_table():
    peten = _row("guatemala-peten", 0.4, 0.9, 0.8, 0.7, 0.7)
    mosq = _row("honduras-moskitia", 0.3, None, 0.9, None, 0.4)
    out = check_prediction([peten, mosq])
    assert out["(a)"] == {"held": True, "found": 0.4, "missed": 0.9, "gap": 0.5, "too small": False}
    assert out["(b)"]["held"] is True
    assert out["(b)"]["too small"] is False
    near = check_prediction([_row("guatemala-peten", 0.4, 0.9, 0.9, 0.89, 0.7), mosq])
    assert near["(b)"]["held"] is True and near["(b)"]["too small"] is True
    assert out["(c)"] == {"held": True, "Petén": 0.7, "Mosquitia": 0.4}
    assert check_prediction([mosq]) == {"note": "Petén could not be read"}
    assert check_prediction([peten])["(c)"]["held"] is None
    table = render_table([peten, mosq])
    assert (
        "| Petén, Guatemala | 30 / 25 | 40 % / 90 % | 80 % / 70 % | 90 / 85 | 70 % / 50 % |"
        in table
    )
    assert (
        "| Mosquitia, Honduras | 30 / 25 | 30 % / – | 90 % / – | 90 / 85 | 40 % / 50 % |" in table
    )


def test_committed_doc_table_matches_committed_results():
    import json
    from pathlib import Path

    from understory_core.patch_cover import TABLE_END, TABLE_START

    root = Path(__file__).resolve().parents[3]
    rows = json.loads((root / "results/public-coherence/patch-cover.json").read_text())["sites"]
    doc = (root / "docs/CLEARING_PATCHES.md").read_text()
    inside = doc[doc.index(TABLE_START) + len(TABLE_START) : doc.index(TABLE_END)].strip()
    assert inside == render_table(rows)
