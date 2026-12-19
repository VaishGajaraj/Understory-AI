"""What share of a site's 2020 loss area does the watch flag?

Recall in the rest of the whitepaper is a share of cells at least half
cleared in 2020 in closed forest. Alert products are judged differently:
by the share of the year's loss *area* that their alerts cover. This
module scores the two-signal watch that way. It flags every cell above
the threshold set for 1 % false alarms on stable forest, and weights each
cell by the share of it that Hansen marks as lost in 2020, so a cell a
quarter cleared counts a quarter.

The cell figure counts only closed forest (2000 canopy cover of at least
70 %); the area figure counts all loss, so it is also given for closed
forest alone.

It splits the loss area by how much of its cell was lost, at least half,
a quarter to a half, a tenth to a quarter and under a tenth, and reports
each part's share of the loss area and the share of it flagged. The area
found is the sum over the parts, so the table shows where the missing
area sits.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from understory_core.alert_anatomy import site_inputs
from understory_core.miss_anatomy import FALSE_ALARM_RATE, WATCH
from understory_core.public_coherence import (
    DETECTION_INTERVAL_DAYS,
    MIN_TREECOVER_FOREST,
    Site,
)
from understory_core.thresholds import calibrate, flag

BINS = (
    ("at least half", 0.5, 1.01),
    ("a quarter to a half", 0.25, 0.5),
    ("a tenth to a quarter", 0.1, 0.25),
    ("under a tenth", 0.0, 0.1),
)


def area_found(share: np.ndarray, flagged: np.ndarray, valid: np.ndarray) -> dict[str, Any]:
    """Loss area flagged overall and by how much of each cell was lost.

    ``share`` is each cell's 2020 loss share (0 to 1, NaN where unknown).
    """
    loss = np.where(valid & np.isfinite(share), share, 0.0)
    total = float(loss.sum())
    if total == 0:
        return {"loss area found": None, "by cell share lost": {}}
    out: dict[str, Any] = {
        "loss area found": round(float(loss[flagged].sum() / total), 4),
        "by cell share lost": {},
    }
    for name, lo, hi in BINS:
        part = (loss > lo if lo == 0 else loss >= lo) & (loss < hi)
        area = float(loss[part].sum())
        out["by cell share lost"][name] = {
            "share of loss area": round(area / total, 4),
            "share flagged": round(float(loss[part & flagged].sum() / area), 4) if area else None,
        }
    return out


def site_area(site: Site) -> dict[str, Any]:
    """The watch at 1 % false alarms on stable forest, scored by 2020 loss area."""
    inputs = site_inputs(site)
    if "status" in inputs:
        return inputs
    score, stable, cleared, valid = (inputs[k] for k in ("score", "stable", "cleared", "valid"))
    threshold, tie_share = calibrate(score[stable], FALSE_ALARM_RATE)
    flagged = valid & flag(score, threshold, tie_share)
    share = inputs["hansen"]["cut-during-2020"]
    with np.errstate(invalid="ignore"):
        closed = inputs["hansen"]["treecover2000"] >= MIN_TREECOVER_FOREST
    in_closed = area_found(share, flagged, valid & closed)
    return {
        "site": site.name,
        "2020 clearings found": round(float(flagged[cleared].mean()), 4),
        **area_found(share, flagged, valid),
        "closed forest": {
            "share of loss area": round(
                float(np.nansum(np.where(valid & closed, share, 0.0)))
                / float(np.nansum(np.where(valid, share, 0.0))),
                4,
            ),
            **in_closed,
        },
    }


def main(argv: list[str] | None = None) -> int:
    """Share of each site's 2020 loss area that the two-signal watch flags."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.public_coherence import SITES, SOURCES

    parser = argparse.ArgumentParser(prog="understory-loss-area", description=main.__doc__)
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    args = parser.parse_args(argv)
    summary = json.loads((args.dir / "summary.json").read_text())
    rows = []
    for row in summary["sites"]:
        result = site_area(SITES[row["site"]])
        rows.append(result)
        print(
            f"{row['site']:20s} cells {result.get('2020 clearings found')} "
            f"area {result.get('loss area found')}",
            flush=True,
        )
    out = args.dir / "loss-area.json"
    out.write_text(
        json.dumps(
            {
                "interval_days": DETECTION_INTERVAL_DAYS,
                "watch": WATCH,
                "false_alarm_rate": FALSE_ALARM_RATE,
                "weight": "each cell's Hansen 2020 loss share",
                "sites": rows,
                "sources": SOURCES,
            },
            indent=2,
        )
        + "\n"
    )
    print(f"wrote {out}")
    return 0
