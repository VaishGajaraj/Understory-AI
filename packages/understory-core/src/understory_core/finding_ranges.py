"""Which of the watch's design choices hold once the ranges are honest?

Section 4.32 found that 95 % ranges that allow for neighbouring cells are
several times wider than ones that treat each cell as independent, and
gave them for the headline recalls only. The watch was built from a
sequence of comparisons, each reported as a single number: watching every
season against reading September-November (section 4.10), backscatter
against coherence (sections 4.5 and 4.17), and adding the second signal
to the first (section 4.17). This module puts a 9 km block-bootstrap range
on the recall gain behind each of those choices, at every site.

All scores are the section 4.17 ones: each season's 12-day VV coherence
and VH drop since winter, ranked against that season's stable forest, the
watch keeping a cell's highest rank, and every score's threshold set at
exactly 1 % false alarms on stable forest within each replicate. Each
replicate draws 100 x 100-cell blocks (~9 km) with replacement and scores
every score on the same draw, so each gain is paired.

A gain is called held when its whole 95 % range is above zero, reversed
when the whole range is below zero, and open otherwise.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from understory_core.alert_anatomy import site_inputs
from understory_core.block_bootstrap import (
    REPLICATES,
    SEED,
    _interval,
    block_ids,
    point,
    weighted_scores,
)
from understory_core.miss_anatomy import FALSE_ALARM_RATE
from understory_core.public_coherence import Site
from understory_core.two_signal_watch import signal_ranks, watch_scores

BLOCK_SIZE = 100
SCORES = ("coherence year-end", "coherence watch", "vh-drop watch", "both watch")
# (choice, better, baseline): the recall gain of ``better`` over ``baseline``.
CHOICES = (
    ("watch every season, coherence", "coherence watch", "coherence year-end"),
    ("backscatter instead of coherence", "vh-drop watch", "coherence watch"),
    ("add backscatter to coherence", "both watch", "coherence watch"),
    ("add coherence to backscatter", "both watch", "vh-drop watch"),
)


def paired_draws(
    scores: dict[str, np.ndarray],
    positive: np.ndarray,
    negative: np.ndarray,
    *,
    size: int = BLOCK_SIZE,
    replicates: int = REPLICATES,
    rate: float = FALSE_ALARM_RATE,
    seed: int = SEED,
) -> dict[str, np.ndarray]:
    """Recall at ``rate`` for every score on the same block-bootstrap replicates."""
    ids = block_ids(positive.shape, size)
    used = np.unique(ids[positive | negative])
    block_of = np.full(ids.max() + 1, -1)
    block_of[used] = np.arange(used.size)
    prepared = {}
    for name, score in scores.items():
        order = np.argsort(score[negative], kind="stable")
        prepared[name] = (
            score[positive],
            block_of[ids[positive]],
            score[negative][order],
            block_of[ids[negative]][order],
        )
    rng = np.random.default_rng(seed)
    draws: dict[str, list[float]] = {n: [] for n in scores}
    for _ in range(replicates):
        weights = rng.multinomial(used.size, np.full(used.size, 1.0 / used.size)).astype(float)
        first = next(iter(prepared.values()))
        if weights[first[1]].sum() == 0:
            continue
        for name, (pos, pos_b, neg, neg_b) in prepared.items():
            _, recall = weighted_scores(pos, weights[pos_b], neg, weights[neg_b], rate)
            draws[name].append(recall)
    return {n: np.asarray(d) for n, d in draws.items()}


def verdict(interval: list[float]) -> str:
    """Held, reversed or open, from a 95 % range on a gain."""
    if interval[0] > 0:
        return "held"
    if interval[1] < 0:
        return "reversed"
    return "open"


def choice_ranges(
    scores: dict[str, np.ndarray], positive: np.ndarray, negative: np.ndarray, **kwargs: Any
) -> dict[str, Any]:
    """Point gain, 95 % range and verdict for every choice in ``CHOICES``."""
    estimate = point(scores, positive, negative)
    draws = paired_draws(scores, positive, negative, **kwargs)
    out = {}
    for choice, better, baseline in CHOICES:
        gain = estimate[better]["recall at 1 %"] - estimate[baseline]["recall at 1 %"]
        interval = _interval(list(draws[better] - draws[baseline]))
        out[choice] = {
            "gain": round(gain, 4),
            "range": interval,
            "verdict": verdict(interval),
        }
    return {"recall at 1 %": {n: estimate[n]["recall at 1 %"] for n in scores}, "choices": out}


def site_ranges(site: Site) -> dict[str, Any]:
    """9 km ranges on the gain behind each of the watch's design choices at one site."""
    inputs = site_inputs(site)
    if "status" in inputs:
        return inputs
    stable, cleared = inputs["stable"], inputs["cleared"]
    all_scores = watch_scores(signal_ranks(inputs["coherence"], inputs["vh"], stable))
    scores = {name: all_scores[name] for name in SCORES}
    return {
        "site": site.name,
        "n cleared": int(cleared.sum()),
        "n stable forest": int(stable.sum()),
        **choice_ranges(scores, cleared, stable),
    }


def tally(rows: list[dict[str, Any]]) -> dict[str, dict[str, int]]:
    """For each choice, how many sites hold, reverse or stay open."""
    out: dict[str, dict[str, int]] = {}
    for choice, _, _ in CHOICES:
        counts = {"held": 0, "reversed": 0, "open": 0}
        for row in rows:
            if "choices" in row:
                counts[row["choices"][choice]["verdict"]] += 1
        out[choice] = counts
    return out


def main(argv: list[str] | None = None) -> int:
    """9 km block-bootstrap ranges on the gains behind the watch's design choices."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.public_coherence import SITES, SOURCES

    parser = argparse.ArgumentParser(prog="understory-finding-ranges", description=main.__doc__)
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    args = parser.parse_args(argv)
    summary = json.loads((args.dir / "summary.json").read_text())
    rows = []
    for row in summary["sites"]:
        result = site_ranges(SITES[row["site"]])
        rows.append(result)
        line = {c: (v["gain"], v["range"]) for c, v in result.get("choices", {}).items()}
        print(f"{row['site']:20s} {line or result.get('status')}", flush=True)
    counts = tally(rows)
    print(json.dumps(counts, indent=1))
    out = args.dir / "finding-ranges.json"
    out.write_text(
        json.dumps(
            {
                "false_alarm_rate": FALSE_ALARM_RATE,
                "replicates": REPLICATES,
                "block size (cells)": BLOCK_SIZE,
                "cell": "3 arcseconds, about 90 m",
                "interval": "2.5th to 97.5th percentile of the paired replicate gains",
                "verdict": "held: range above zero; reversed: below zero; open: spans zero",
                "choices": [{"choice": c, "better": b, "baseline": a} for c, b, a in CHOICES],
                "tally": counts,
                "sites": rows,
                "sources": SOURCES,
            },
            indent=2,
        )
        + "\n"
    )
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
