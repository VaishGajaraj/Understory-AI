"""Offline tests for the coherence-versus-backscatter comparison; no network."""

from __future__ import annotations

import numpy as np
import pytest
from understory_core import public_coherence as pc
from understory_core import public_fusion as pf


def test_fit_logistic_ranks_the_informative_feature():
    rng = np.random.default_rng(0)
    y = (rng.random(4000) < 0.1).astype(float)
    x = np.column_stack([rng.normal(0, 1, 4000) + 2 * y, rng.normal(0, 1, 4000)])
    model = pf.fit_logistic(x, y)
    assert model["beta"][1] > 1.0
    assert abs(model["beta"][2]) < 0.2
    with pytest.raises(ValueError):
        pf.fit_logistic(x, np.zeros(4000))


def test_fusion_scores_credits_backscatter_when_only_backscatter_moves():
    rng = np.random.default_rng(2)
    shape = (60, 200)
    positives = rng.random(shape) < 0.1
    negatives = ~positives
    noise = {k: rng.normal(0, 1, shape) for k in pf.FEATURE_SETS["both"]}
    noise["vh"] = noise["vh"] - 3.0 * positives  # VH drops where cleared
    out = pf.fusion_scores(noise, positives, negatives)
    assert [s["test"] for s in out["splits"]] == ["east", "west"]
    for split in out["splits"]:
        scores = split["scores"]
        assert scores["backscatter"]["auc"] > 0.95
        assert scores["both"]["auc"] > 0.95
        assert scores["coherence"]["auc"] == pytest.approx(0.5, abs=0.06)
        assert scores["vh-drop"]["auc"] > 0.9  # carries the baseline noise too


def test_amp_layers_decode_to_db(monkeypatch):
    class Source:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self, band):
            dn = np.zeros((pc.TILE_PX, pc.TILE_PX), dtype=np.uint16)
            dn[0, 0] = 1000  # 20*log10(1000) - 83 = -23 dB
            return dn

    monkeypatch.setattr(pc.rasterio, "open", lambda url: Source())
    site = pc.Site("x", -7, -56, "test")
    out = pc.read_gssic(site, "fall", "AMP", "vh")
    assert out is not None
    assert out[0, 0] == pytest.approx(-23.0)
    assert np.isnan(out[0, 1])


def _site(rng: np.random.Generator, shift: float, n: int = 3000) -> pf.SiteData:
    positive = rng.random(n) < 0.1
    x = rng.normal(0, 1, (n, len(pf.FEATURE_SETS["both"])))
    x[:, 0] += 3.0 * positive  # coherence rises where cleared
    x[:, 0] += shift  # and the whole site sits higher
    return x, positive, ~positive


def test_transfer_keeps_ranking_but_a_carried_threshold_drifts():
    rng = np.random.default_rng(3)
    cells = {"a": _site(rng, 0.0), "b": _site(rng, 0.0), "c": _site(rng, 2.0)}
    out = pf.transfer_scores(cells)
    runs = {(tuple(r["train"]), r["test"]): r["sets"] for r in out["runs"]}
    assert len(runs) == 9  # 3 test sites x (2 single + 1 pooled)
    same = runs[(("a",), "b")]["coherence"]
    shifted = runs[(("a",), "c")]["coherence"]
    assert same["auc"] > 0.95 and shifted["auc"] > 0.95
    assert same["carried"]["false_alarm_rate"] < 0.03
    assert shifted["carried"]["false_alarm_rate"] > 0.2  # the threshold no longer fits
    assert shifted["local"]["false_alarm_rate"] <= 0.0101


def test_site_summary_picks_best_season_and_averages_fusion():
    from understory_core.public_fusion import site_summary

    def level(auc, recall):
        return {"level": {"stable-forest": {"auc": auc, "operating_points": [{"recall": recall}]}}}

    bins = [{"recall": 0.1}, {"recall": 0.8}]
    result = {
        "site": "s",
        "biome": "b",
        "groups": {
            "loss-history": {"stable-forest": {"n_cells": 10}, "cut-during-2020": {"n_cells": 2}}
        },
        "detection": {
            "seasons": {"summer": level(0.9, 0.5), "fall": level(0.8, 0.3)},
            "by_loss_share": {"fall": {"operating_points": [{"bins": bins}]}},
        },
        "backscatter_fusion": {
            "seasons": {
                "fall": {
                    "splits": [
                        {"scores": {"both": {"auc": 0.9, "operating_points": [{"recall": 0.4}]}}},
                        {"scores": {"both": {"auc": 0.9, "operating_points": [{"recall": 0.6}]}}},
                    ]
                }
            }
        },
    }
    row = site_summary(result)
    assert row["best_season"] == "summer"
    assert row["seasons"]["fall"] == {"auc": 0.8, "recall_1pct": 0.3}
    assert row["fall_recall_mostly_cleared"] == 0.8
    assert row["fall_fusion_mean_recall"] == {"both": 0.5}
    assert row["cells"] == {"stable-forest": 10, "cut-during-2020": 2}
