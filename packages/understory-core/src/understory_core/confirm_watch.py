"""Does asking a later season to confirm an alert weed out false alarms?

Operational alert systems grade their alerts: a first sighting is low
confidence, and an alert becomes high confidence when later images still
show the change. A clearing stays open for months; noise and passing
wetness do not. This module tests that idea on section 4.19's no-label
watch (the cleaned two-signal season watch at a 1 % yearly budget):

1. record the season each alert was first raised in (March-May,
   June-August or September-November 2020);
2. call a spring or summer alert confirmed when, in some later season,
   the cell still ranks in the top 10 %, 5 % or 1 % of the watched
   forest on either signal; fall alerts have no later season in the data
   and stay pending;
3. score the confirmed alerts alone, and the confirmed with the pending.

Labels are used only to score the result.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from understory_core.public_coherence import Site

LEVELS = (0.90, 0.95, 0.99)  # rank a later season must reach to confirm
SET = "both"


def first_flag_season(
    signals: dict[str, dict[str, np.ndarray]], forest: np.ndarray, *, seed: int = 0
) -> np.ndarray:
    """Season index (0-2) each cell was first flagged in by the cleaned watch; -1 if never.

    Mirrors ``two_signal_sequential.sequential_flags`` step for step, with
    the same random draws, so its flags are the same as that watch's.
    """
    from understory_core.sequential_calibration import YEAR_RATE, _flag
    from understory_core.two_signal_sequential import SIGNAL_SETS, season_score
    from understory_core.two_signal_watch import GROWING

    rng = np.random.default_rng(seed)
    per_season = YEAR_RATE / len(GROWING)
    out = np.full(forest.shape, -1, dtype=np.int8)
    for set_name, names in SIGNAL_SETS.items():
        cleaned = np.zeros(forest.shape, bool)
        for i, s in enumerate(GROWING):
            whole = season_score(signals, names, s, forest)
            _flag(whole, whole[forest], per_season, rng)  # the self-watch's draws
            unflagged = forest & ~cleaned
            kept = season_score(signals, names, s, unflagged)
            new = _flag(kept, kept[unflagged], per_season, rng) & unflagged
            cleaned |= new
            if set_name == SET:
                out[new] = i
    return out


def confirmed(first: np.ndarray, later_ranks: list[np.ndarray], level: float) -> np.ndarray:
    """Alerts that rank at ``level`` or above in some season after the one that raised them.

    ``later_ranks[i]`` is every cell's rank in season ``i``; an alert first
    raised in the last season has no later season and is never confirmed.
    """
    out = np.zeros(first.shape, bool)
    for i in range(len(later_ranks) - 1):
        later = np.max(np.stack(later_ranks[i + 1 :]), 0)
        out |= (first == i) & (later >= level)
    return out


def rates(flags: np.ndarray, stable: np.ndarray, cleared: np.ndarray) -> dict[str, float | None]:
    """Shares of clearing found and stable forest flagged; None where a class is empty.

    A mean over no cells is NaN, which json writes as a bare NaN that strict
    JSON readers refuse.
    """

    def share(selection: np.ndarray) -> float | None:
        return round(float(selection.mean()), 4) if selection.size else None

    return {
        "2020 clearings found": share(flags[cleared]),
        "false alarms on stable forest": share(flags[stable]),
    }


def site_confirm_watch(site: Site) -> dict[str, Any]:
    """The no-label watch's alerts by season, confirmed or not, at one site."""
    from understory_core.two_signal_sequential import (
        SIGNAL_SETS,
        season_score,
        sequential_flags,
        site_signals,
    )
    from understory_core.two_signal_watch import GROWING

    inputs = site_signals(site)
    if "status" in inputs:
        return inputs
    signals, forest = inputs["signals"], inputs["forest"]
    stable, cleared = inputs["stable"], inputs["cleared"]
    first = first_flag_season(signals, forest)
    flagged = first >= 0
    if not np.array_equal(flagged, sequential_flags(signals, forest)[f"{SET} cleaned-watch"]):
        raise RuntimeError(f"{site.name}: season record does not match the section 4.19 watch")
    ranks = [season_score(signals, SIGNAL_SETS[SET], s, forest) for s in GROWING]
    last = len(GROWING) - 1
    pending = first == last
    by_season = {
        s: {
            "share of alerts": round(float((first == i).sum() / max(1, flagged.sum())), 4),
            # Among alerts on labelled ground (2020 clearing or stable forest),
            # the project-wide convention; alerts on other forest are left out.
            "share of alerts on 2020 clearing": round(
                float((first == i)[cleared].sum() / max(1, (first == i)[stable | cleared].sum())),
                4,
            ),
        }
        for i, s in enumerate(GROWING)
    }
    levels = {}
    for level in LEVELS:
        ok = confirmed(first, ranks, level)
        early = flagged & ~pending
        levels[f"top {round((1 - level) * 100)} %"] = {
            "share of spring and summer alerts confirmed": round(
                float(ok.sum() / max(1, early.sum())), 4
            ),
            "share of spring and summer alerts on 2020 clearing confirmed": round(
                float(ok[cleared].sum() / max(1, early[cleared].sum())), 4
            ),
            "share of spring and summer false alarms confirmed": round(
                float(ok[stable].sum() / max(1, early[stable].sum())), 4
            ),
            "confirmed alone": rates(ok, stable, cleared),
            "confirmed and pending": rates(ok | pending, stable, cleared),
        }
    return {
        "site": site.name,
        "all alerts": rates(flagged, stable, cleared),
        "by first season": by_season,
        "confirmation": levels,
    }


def main(argv: list[str] | None = None) -> int:
    """Grade the no-label watch's alerts by whether a later season confirms them, at every site."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.public_coherence import SITES, SOURCES

    parser = argparse.ArgumentParser(prog="understory-confirm-watch", description=main.__doc__)
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    parser.add_argument(
        "--sites", nargs="*", help="run only these sites and keep the others from the last run"
    )
    args = parser.parse_args(argv)
    summary = json.loads((args.dir / "summary.json").read_text())
    out = args.dir / "confirm-watch.json"
    kept = {}
    if args.sites:
        known = [r["site"] for r in summary["sites"]]
        unknown = sorted(set(args.sites) - set(known))
        if unknown:
            parser.error(f"unknown sites: {', '.join(unknown)}")
        if out.exists():
            kept = {s["site"]: s for s in json.loads(out.read_text())["sites"]}
        missing = [n for n in known if n not in args.sites and n not in kept]
        if missing:
            parser.error(f"--sites would drop {', '.join(missing)}; run every site first")
    rows = []
    for row in summary["sites"]:
        if args.sites and row["site"] not in args.sites:
            if row["site"] in kept:
                rows.append(kept[row["site"]])
            continue
        result = site_confirm_watch(SITES[row["site"]])
        rows.append(result)
        print(f"{row['site']:20s} {result.get('status') or result['confirmation']}", flush=True)
    out.write_text(
        json.dumps(
            {
                "watch": "cleaned two-signal season watch, 1 % yearly budget (section 4.19)",
                "confirmed": "a spring or summer alert whose cell ranks at the level or above "
                "on either signal against the watched forest in a later season of 2020",
                "pending": "fall alerts, with no later season in the data",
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
