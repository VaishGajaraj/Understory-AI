"""Do the watch's false alarms come in hotspots a field team could check once?

Section 4.49 found that most false alarms are on forest no one cut. If
they are scattered evenly, every one is its own field visit. If they
crowd into a few square kilometres, a team can check those places once,
learn what raises the alarm there (a wetland, a steep slope, a plantation
cut on a short rotation), and mask or explain the rest.

For each site the watch is set at 1 % and 0.1 % false alarms on stable
forest, as in section 4.17. The site is cut into square blocks about
1 km and 5 km across, and only blocks that are at least a quarter
stable forest are kept. For each block size the module reports how many
blocks hold half the false alarms, taking the busiest first, and the same
count when the same number of false alarms is placed at random on the
same stable forest. The ratio of the random count to the observed one
says how much more crowded the false alarms are than chance: 1 means no
more than chance, 4 means a field team visits a quarter of the blocks
chance would send it to for the same half.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from understory_core.thresholds import calibrate, flag

RATES = (0.01, 0.001)
# Block sides in ~90 m cells: about 1 km and 5 km.
BLOCKS = {"1 km": 11, "5 km": 55}
HALF = 0.5
MIN_STABLE_SHARE = 0.25
SEED = 37
DRAWS = 20


def block_sums(mask: np.ndarray, side: int) -> np.ndarray:
    """Count of ``mask`` cells in each ``side`` x ``side`` block, dropping ragged edges."""
    rows, cols = (mask.shape[0] // side) * side, (mask.shape[1] // side) * side
    trimmed = mask[:rows, :cols].astype(np.int64)
    return trimmed.reshape(rows // side, side, cols // side, side).sum(axis=(1, 3))


def blocks_for(counts: np.ndarray, share: float = HALF) -> int:
    """Fewest blocks, busiest first, that hold ``share`` of the total count."""
    total = counts.sum()
    if total == 0:
        return 0
    held = np.cumsum(np.sort(counts)[::-1])
    return int(np.searchsorted(held, share * total) + 1)


def crowding(
    alarms: np.ndarray, stable: np.ndarray, side: int, rng: np.random.Generator
) -> dict[str, Any]:
    """Blocks holding half the false alarms, observed and with alarms placed at random."""
    stable_count = block_sums(stable, side)
    kept = stable_count >= MIN_STABLE_SHARE * side * side
    observed = block_sums(alarms & stable, side)[kept]
    n_alarms = int(observed.sum())
    out: dict[str, Any] = {"blocks": int(kept.sum()), "false alarms in them": n_alarms}
    if n_alarms == 0 or not kept.any():
        return out
    rows, cols = stable_count.shape[0] * side, stable_count.shape[1] * side
    trimmed = stable[:rows, :cols]
    block_id = (np.arange(rows)[:, None] // side) * stable_count.shape[1] + (
        np.arange(cols)[None, :] // side
    )
    kept_cells = np.flatnonzero(trimmed & kept.ravel()[block_id])
    cell_block = block_id.ravel()[kept_cells]
    kept_index = np.full(kept.size, -1)
    kept_index[np.flatnonzero(kept.ravel())] = np.arange(int(kept.sum()))
    random = []
    for _ in range(DRAWS):
        picked = rng.choice(kept_cells.size, size=n_alarms, replace=False)
        counts = np.bincount(kept_index[cell_block[picked]], minlength=int(kept.sum()))
        random.append(blocks_for(counts))
    obs, rnd = blocks_for(observed), float(np.mean(random))
    out.update(
        {
            "blocks holding half the false alarms": obs,
            "the same, placed at random": round(rnd, 1),
            "share of blocks holding half": round(obs / int(kept.sum()), 4),
            "crowding": round(rnd / obs, 3) if obs > 0 else None,
            "blocks with no false alarm": round(float((observed == 0).mean()), 4),
        }
    )
    return out


def site_hotspots(site: Any) -> dict[str, Any]:
    """Crowding of the watch's false alarms at one site, by rate and block size."""
    from understory_core.alert_anatomy import site_inputs
    from understory_core.line_reading import recall_at_rate

    inputs = site_inputs(site)
    if "status" in inputs:
        return inputs
    stable, cleared, score = (inputs[k] for k in ("stable", "cleared", "score"))
    rng = np.random.default_rng(SEED)
    out: dict[str, Any] = {"site": site.name, "stable forest cells": int(stable.sum()), "rates": []}
    for rate in RATES:
        threshold, found = recall_at_rate(score[cleared], score[stable], rate)
        flagged = flag(score, threshold, calibrate(score[stable], rate)[1])
        out["rates"].append(
            {
                "false alarm rate": rate,
                "2020 clearings found": round(found, 4),
                **{name: crowding(flagged, stable, side, rng) for name, side in BLOCKS.items()},
            }
        )
    return out


def main(argv: list[str] | None = None) -> int:
    """Whether the watch's false alarms crowd into a few square kilometres."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.public_coherence import SITES, SOURCES

    parser = argparse.ArgumentParser(
        prog="understory-false-alarm-hotspots", description=main.__doc__
    )
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    parser.add_argument(
        "--sites", nargs="*", help="run only these sites and keep the others from the last run"
    )
    args = parser.parse_args(argv)
    summary = json.loads((args.dir / "summary.json").read_text())
    out = args.dir / "false-alarm-hotspots.json"
    kept = {}
    if args.sites and out.exists():
        kept = {s["site"]: s for s in json.loads(out.read_text())["sites"]}
    rows = []
    for row in summary["sites"]:
        if args.sites and row["site"] not in args.sites:
            if row["site"] in kept:
                rows.append(kept[row["site"]])
            continue
        result = site_hotspots(SITES[row["site"]])
        rows.append(result)
        line = [
            (r["false alarm rate"], {b: r[b].get("crowding") for b in BLOCKS})
            for r in result.get("rates", [])
        ]
        print(f"{row['site']:20s} {line or result.get('status')}", flush=True)
    out.write_text(
        json.dumps(
            {
                "score": "two-signal watch (section 4.17), threshold on Hansen stable forest",
                "blocks": (
                    f"squares of {', '.join(f'{v} cells ({k})' for k, v in BLOCKS.items())}, "
                    f"kept if at least {MIN_STABLE_SHARE:.0%} stable forest"
                ),
                "random": f"same count of false alarms on the same stable forest, {DRAWS} draws",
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
