"""Offline tests for the cloud correction under patchy cloud; no network."""

from __future__ import annotations

import numpy as np
from understory_core import patchy_cloud as pc


def test_cloud_mask_hides_half_and_wider_patches_hang_together():
    rng = np.random.default_rng(4)
    agree = {}
    for pattern, sigma in pc.PATCHES.items():
        mask = pc.cloud_mask((200, 200), sigma, rng)
        assert abs(mask.mean() - pc.HIDDEN_SHARE) < 0.01
        agree[pattern] = (mask[:, 1:] == mask[:, :-1]).mean()
    assert 0.45 < agree["at random"] < 0.55
    assert agree["at random"] < agree["in 1 km patches"] < agree["in 10 km patches"]


def test_trial_reports_every_design_at_both_targets():
    rng = np.random.default_rng(8)
    stable = rng.normal(0, 1, (6, 40_000))
    cleared = rng.normal(4, 1, (6, 2_000))
    clean = rng.normal(0, 1, (6, 25_000))
    standing = np.concatenate([rng.normal(0, 1, (6, 24_250)), rng.normal(4, 1, (6, 750))], 1)
    signals = np.concatenate([stable, cleared, clean, standing], axis=1)
    edges = np.cumsum([0, 40_000, 2_000, 25_000, 25_000])
    groups = {"stable": np.arange(edges[0], edges[1]), "cleared": np.arange(edges[1], edges[2])}
    pools = {pc.CLEAN: np.arange(edges[2], edges[3]), pc.UNCHECKED: np.arange(edges[3], edges[4])}
    visible = np.zeros(signals.shape[1], bool)
    visible[edges[1] : edges[2]] = True
    visible[edges[4] - 750 : edges[4]] = True
    clouds = {p: rng.random(signals.shape[1]) < 0.5 for p in pc.PATCHES}
    results = [pc.trial(signals, groups, pools, visible, clouds, rng) for _ in range(4)]
    for target in pc.MULTIPLE:
        for pattern in pc.PATCHES:
            for name in pc.design_names(pattern):
                s = pc.summarize(results, target, name)
                low = s["false alarms, 10th percentile"]
                high = s["false alarms, 90th percentile"]
                assert low <= s["median false alarms"] <= high
                assert 0 < s["mean recall"] <= 1


def test_summarize_with_no_draws_is_empty():
    assert pc.summarize([], 0.01, pc.CLEAN) == {}
