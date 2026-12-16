"""Can a watch with no labels for the watched area be run at stricter rates?

Section 4.19 set the two-signal watch's threshold on the watched forest
itself, each season at a third of a 1 % yearly budget, dropping cells
flagged earlier in the year. The forest it calibrates on still holds the
year's clearings, which it cannot tell apart. At 1 % that costs little
where clearing is rare. Section 4.37 found that stricter rates make the
labelled watch's alerts worth acting on, so this module runs the
self-set ("cleaned") watch at the same rates: 1 %, 0.3 %, 0.1 % and
0.03 % a year.

A self-set watch flags about ``rate`` of the watched forest whatever is
in it. Once a forest's 2020 clearing is a larger share than the budget,
the flags are spent on clearings before stable forest, so recall cannot
exceed ``rate / clearing share`` and false alarms fall below the target.
The module reports that ceiling beside the measured recall, the realised
false-alarm rate, and the labelled watch's recall at the same rate from
section 4.37.
"""

from __future__ import annotations

from typing import Any

from understory_core.operating_points import RATES
from understory_core.public_coherence import Site
from understory_core.sequential_calibration import score
from understory_core.two_signal_sequential import sequential_flags, site_signals

WATCH = "both cleaned-watch"


def ceiling(rate: float, clearing_share: float) -> float:
    """Most of the clearing a self-set watch can flag if every flag lands on it."""
    if clearing_share <= 0:
        return 1.0
    return min(1.0, rate / clearing_share)


def site_self_set_rates(site: Site, rates: tuple[float, ...] = RATES) -> dict[str, Any]:
    """The self-set two-signal watch at each yearly false-alarm budget at one site."""
    inputs = site_signals(site)
    if "status" in inputs:
        return inputs
    forest, stable, cleared = inputs["forest"], inputs["stable"], inputs["cleared"]
    share = float(cleared[forest].mean())
    rows = []
    for rate in rates:
        result = score(sequential_flags(inputs["signals"], forest, rate=rate), stable, cleared)[
            WATCH
        ]
        rows.append(
            {
                "yearly budget": rate,
                "false alarms on stable forest": result["false_alarm"],
                "recall": result["recall"],
                "ceiling": round(ceiling(rate, share), 4),
            }
        )
    return {
        "site": site.name,
        "forest cells": int(forest.sum()),
        "share of forest cleared in 2020": round(share, 4),
        "rates": rows,
    }


def main(argv: list[str] | None = None) -> int:
    """The self-set two-signal watch at 1 %, 0.3 %, 0.1 % and 0.03 % yearly budgets."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.public_coherence import SITES, SOURCES

    parser = argparse.ArgumentParser(prog="understory-self-set-rates", description=main.__doc__)
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    args = parser.parse_args(argv)
    summary = json.loads((args.dir / "summary.json").read_text())
    labelled = {
        s["site"]: {p["false alarm rate"]: p["recall"] for p in s.get("points", [])}
        for s in json.loads((args.dir / "operating-points.json").read_text())["sites"]
    }
    rows = []
    for row in summary["sites"]:
        result = site_self_set_rates(SITES[row["site"]])
        for r in result.get("rates", []):
            r["labelled watch recall"] = labelled.get(row["site"], {}).get(r["yearly budget"])
        rows.append(result)
        line = [
            (r["yearly budget"], r["false alarms on stable forest"], r["recall"], r["ceiling"])
            for r in result.get("rates", [])
        ]
        print(
            f"{row['site']:20s} {result.get('share of forest cleared in 2020')} {line}", flush=True
        )
    out = args.dir / "self-set-rates.json"
    out.write_text(
        json.dumps(
            {
                "score": "self-set two-signal watch, dropping cells flagged earlier (section 4.19)",
                "yearly budgets": list(RATES),
                "ceiling": "budget divided by the share of watched forest cleared in 2020",
                "labelled watch": (
                    "two-signal watch with thresholds on stable forest (section 4.37)"
                ),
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
