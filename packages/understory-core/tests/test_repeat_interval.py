"""Offline tests for scoring coherence by repeat interval; no network."""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
from understory_core import repeat_interval as ri


def _masks(n: int = 600) -> tuple[np.ndarray, np.ndarray]:
    pos = np.zeros((2, n), bool)
    neg = np.zeros((2, n), bool)
    pos[0] = True
    neg[1] = True
    return pos, neg


def test_score_layer_keeps_the_direction_that_ranks_clearings_higher():
    rng = np.random.default_rng(0)
    pos, neg = _masks()
    layer = np.vstack([rng.uniform(0.0, 0.5, 600), rng.uniform(0.5, 1.0, 600)])
    out = ri.score_layer(layer, pos, neg)
    assert out["clearings score"] == "lower"
    assert out["auc"] == 1.0
    assert out["recall at 1 %"] == 1.0
    assert out["median, cleared"] < out["median, stable forest"]
    assert ri.score_layer(-layer, pos, neg)["clearings score"] == "higher"


def test_score_layer_reports_missing_and_too_few_cells():
    pos, neg = _masks()
    assert ri.score_layer(None, pos, neg) == {"status": "missing"}
    sparse = np.full((2, 600), np.nan)
    assert ri.score_layer(sparse, pos, neg)["status"] == "too-few-cells"


def test_mean_coherence_skips_missing_layers_and_cells():
    a = np.array([[0.2, np.nan, np.nan]])
    b = np.array([[0.4, 0.6, np.nan]])
    out = ri.mean_coherence({6: None, 12: a, 24: b})
    assert out is not None
    np.testing.assert_allclose(out[0, :2], [0.3, 0.6])
    assert np.isnan(out[0, 2])
    assert ri.mean_coherence({6: None}) is None


def test_best_interval_prefers_recall_then_auc():
    rows = {
        "6": {"status": "missing"},
        "12": {"auc": 0.9, "recall at 1 %": 0.5},
        "24": {"auc": 0.95, "recall at 1 %": 0.5},
        "48": {"auc": 0.99, "recall at 1 %": 0.4},
    }
    assert ri.best_interval(rows) == "24"
    assert ri.best_interval({"6": {"status": "missing"}}) is None


def test_site_intervals_compares_each_interval_with_12_days_on_its_cells(monkeypatch):
    rng = np.random.default_rng(1)
    n = 600
    pos = np.zeros((2, n), bool)
    neg = np.zeros((2, n), bool)
    pos[0], neg[1] = True, True
    strong = np.vstack([rng.uniform(0.5, 1.0, n), rng.uniform(0.0, 0.5, n)])
    six = strong.copy()
    six[:, n // 2 :] = np.nan
    layers = {"COH06": six, "COH12": strong * 0.5}
    monkeypatch.setattr(ri, "read_hansen", lambda site: {})
    monkeypatch.setattr(ri, "loss_history_masks", lambda hansen: {ri.CLEARING: pos, ri.STABLE: neg})
    monkeypatch.setattr(ri, "read_gssic", lambda site, season, layer, pol="vv": layers.get(layer))
    out = ri.site_intervals(SimpleNamespace(name="test"))  # type: ignore[arg-type]
    six_row = out["by interval (days)"]["6"]
    assert six_row["n cleared"] == n // 2
    assert six_row["12-day on the same cells"]["n cleared"] == n // 2
    assert "12-day on the same cells" not in out["by interval (days)"]["12"]
    assert out["by interval (days)"]["24"] == {"status": "missing"}
    assert out["decay fit"]["tau"] == {"status": "missing"}
