"""Can the clean-up step be chosen without any loss labels?

Section 4.29 chose between no clean-up, a minimum patch of four cells and
a one-cell ring on half a tile with labels. Many regions have no recent
loss map at all, so this module looks for a rule that needs none.

The patch filter helps where false alarms are lone cells and clearings
are blocks; the ring helps where clearings are small plots with a strong
centre. One label-free number separates these: among the watch's top
1 % of scores over closed forest (2000 canopy cover of at least 70 %,
from a tree-cover map, not a loss map), the share that have no other
top-1 % cell among their eight neighbours. The rule uses the ring where
that share is at least a cut-off and the patch filter elsewhere.

The cut-off is chosen leave one site out: for each site, the cut-off
that gives the most loss area on the other sites' half tiles (the middle
one, when several tie) is applied to this site's halves. The gains come
from `clean-up-choice.json`, so each half's steps are scored exactly as in
section 4.29.
"""

from __future__ import annotations

from typing import Any

import numpy as np
from scipy import ndimage

from understory_core.alert_anatomy import site_inputs
from understory_core.public_coherence import MIN_TREECOVER_FOREST, Site

TOP_SHARE = 0.01
CUTOFFS = tuple(round(c, 2) for c in np.arange(0.05, 0.55, 0.05))
EIGHT_WAY = np.ones((3, 3), int)
HALVES = ("west", "east")


def lone_share(score: np.ndarray, forest: np.ndarray) -> float | None:
    """Share of the top 1 % of forest scores with no top-1 % neighbour."""
    ok = forest & np.isfinite(score)
    if not ok.any():
        return None
    threshold = np.quantile(score[ok], 1 - TOP_SHARE)
    top = ok & (score >= threshold)  # ">=" keeps ties at the top of a ranked score
    if not top.any():
        return None
    neighbours = ndimage.convolve(top.astype(int), EIGHT_WAY, mode="constant") - top
    return round(float((top & (neighbours == 0)).sum() / top.sum()), 4)


def pick(lone: float | None, cutoff: float) -> str:
    """The ring where top alerts are mostly lone, the patch filter elsewhere."""
    return "ring at 95 %" if lone is not None and lone >= cutoff else "patch of 4"


def gain(half: dict[str, Any], step: str) -> float:
    """Loss area found by ``step`` on a half, less that found with no step."""
    return (half[step] or 0.0) - (half["none"] or 0.0)


def leave_one_out(halves: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Choose the cut-off on the other sites and apply it to each site's halves.

    Each item of ``halves`` has the site, the half, its lone share and its
    step scores. Returns one row per half with the cut-off used, the step
    picked and its gain over no step.
    """
    rows = []
    for item in halves:
        others = [h for h in halves if h["site"] != item["site"]]
        totals = {c: sum(gain(h["scores"], pick(h["lone"], c)) for h in others) for c in CUTOFFS}
        top = max(totals.values())
        tied = [c for c in CUTOFFS if totals[c] >= top - 1e-9]
        cutoff = tied[len(tied) // 2]  # the middle of the best cut-offs, not an end
        step = pick(item["lone"], cutoff)
        rows.append(
            {
                "site": item["site"],
                "half": item["half"],
                "lone share": item["lone"],
                "cut-off": cutoff,
                "step": step,
                "gain over none": round(gain(item["scores"], step), 4),
            }
        )
    return rows


def policies(halves: list[dict[str, Any]], rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Mean and worst gain over no step for each way of choosing."""

    def stats(gains: list[float]) -> dict[str, float | int]:
        return {
            "mean gain": round(float(np.mean(gains)), 4),
            "worst": round(min(gains), 4),
            "halves losing over half a point": sum(g < -0.005 for g in gains),
        }

    return {
        "label-free rule": stats([r["gain over none"] for r in rows]),
        "always the patch filter": stats([gain(h["scores"], "patch of 4") for h in halves]),
        "always the ring": stats([gain(h["scores"], "ring at 95 %") for h in halves]),
        "best in hindsight": stats(
            [
                max(0.0, gain(h["scores"], "patch of 4"), gain(h["scores"], "ring at 95 %"))
                for h in halves
            ]
        ),
    }


def site_lone_shares(site: Site) -> dict[str, float | None] | dict[str, Any]:
    """Lone share of the watch's top scores on each half of the tile."""
    inputs = site_inputs(site)
    if "status" in inputs:
        return inputs
    score, valid = inputs["score"], inputs["valid"]
    with np.errstate(invalid="ignore"):
        forest = valid & (inputs["hansen"]["treecover2000"] >= MIN_TREECOVER_FOREST)
    half = score.shape[1] // 2
    return {
        "west": lone_share(score[:, :half], forest[:, :half]),
        "east": lone_share(score[:, half:], forest[:, half:]),
    }


def main(argv: list[str] | None = None) -> int:
    """Choose the clean-up step from a label-free number and score it."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.public_coherence import SITES, SOURCES

    parser = argparse.ArgumentParser(prog="understory-label-free-choice", description=main.__doc__)
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    args = parser.parse_args(argv)
    choice = json.loads((args.dir / "clean-up-choice.json").read_text())
    halves = []
    for row in choice["sites"]:
        if "west" not in row:
            continue
        lone = site_lone_shares(SITES[row["site"]])
        print(f"{row['site']:20s} lone share {lone}", flush=True)
        halves += [
            {"site": row["site"], "half": h, "lone": lone.get(h), "scores": row[h]} for h in HALVES
        ]
    rows = leave_one_out(halves)
    out = args.dir / "label-free-choice.json"
    out.write_text(
        json.dumps(
            {
                "measure": "share of the top 1 % of closed-forest scores with no top-1 % neighbour",
                "rule": "ring at 95 % where the share is at least the cut-off, else patch of 4",
                "cut-offs tried": list(CUTOFFS),
                "policies": policies(halves, rows),
                "halves": rows,
                "sources": SOURCES,
            },
            indent=2,
        )
        + "\n"
    )
    print(f"wrote {out}")
    return 0
