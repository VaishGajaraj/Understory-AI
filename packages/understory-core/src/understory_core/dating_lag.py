"""How much of a one-year validation's false alarms is the optical dating lag?

Section 4.48 found that forest the watch flags in 2020 and Hansen dates as
cut in 2021 was mostly first flagged in September–November: clearing late
in 2020 that Landsat first saw, and so dated, in 2021. The paper's own
benchmark never counts those alerts against the watch, because its
negatives are forest with no loss at all through 2023. A validation team
scoring a year of NISAR alerts against that year's optical loss has no
such luxury: its negatives are forest still standing at the end of the
year, and next year's clearings are in them.

This module scores the watch the way that team would, on 2020, and splits
the false alarms by what Hansen later records on the cell:

- cut in 2021, first flagged in the fall: the dating lag;
- cut in 2021, first flagged in spring or summer;
- cut in 2022-2023;
- cut only when 2021 and 2022-2023 are added together;
- partly lost in 2021-2023 (over 5 % of the cell but under half);
- no loss through 2023.

It then applies the rule from lesson 29, counting fall alerts on forest
Hansen dates to the next year as hits, and reports the false-alarm rate
that leaves and the hits it adds for every 100 the strict score finds.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from understory_core.later_clearing import (
    GROWING,
    PRIOR,
    PRIOR_LOSS_SHARE,
    first_alert_season,
    read_loss_share,
)
from understory_core.public_coherence import MIN_LOSS_FRACTION, MIN_TREECOVER_FOREST, Site
from understory_core.thresholds import calibrate, flag, tie_draw

RATES = (0.01, 0.001)
NEXT = (21, 21)
LATER = (22, 23)
FALL = GROWING.index("fall")
CLASSES = (
    "cut next year, first flagged in the fall",
    "cut next year, first flagged earlier",
    "cut two or three years on",
    "cut by 2023, split across years",
    "partly lost later",
    "no loss through 2023",
)


def classify(
    first: np.ndarray,
    cut_next: np.ndarray,
    cut_later: np.ndarray,
    any_later: np.ndarray,
    cut_split: np.ndarray | None = None,
) -> np.ndarray:
    """Index into ``CLASSES`` for every cell, by what Hansen records after the alert year.

    ``cut_split`` marks cells cut by 2023 only when 2021 and 2022-2023 are
    added together (each period alone is under the cut fraction).
    """
    out = np.full(first.shape, CLASSES.index("no loss through 2023"), dtype=np.int8)
    out[any_later] = CLASSES.index("partly lost later")
    if cut_split is not None:
        out[cut_split] = CLASSES.index("cut by 2023, split across years")
    out[cut_later] = CLASSES.index("cut two or three years on")
    out[cut_next] = CLASSES.index("cut next year, first flagged earlier")
    out[cut_next & (first == FALL)] = CLASSES.index("cut next year, first flagged in the fall")
    return out


def lag_score(
    flagged: np.ndarray,
    classes: np.ndarray,
    standing: np.ndarray,
    cleared: np.ndarray,
    rate: float,
) -> dict[str, Any]:
    """Score a year's alerts against forest standing at its end, with and without the lag rule.

    ``rate`` is the false-alarm rate the threshold was set to on forest
    with no loss at all; the year-end rates are given as multiples of it.
    """
    n_standing = int(standing.sum())
    alarms = standing & flagged
    n_alarms = int(alarms.sum())
    hits = int((cleared & flagged).sum())
    out: dict[str, Any] = {
        "standing forest cells": n_standing,
        "false alarms": n_alarms,
        "hits": hits,
    }
    if n_standing == 0 or n_alarms == 0:
        return out
    picked = classes[alarms]
    lagged = int((picked == 0).sum())
    year_end = n_alarms / n_standing
    out.update(
        {
            "share of false alarms": {
                name: round(float((picked == i).mean()), 4) for i, name in enumerate(CLASSES)
            },
            "false alarms, times the target": round(year_end / rate, 3),
            # Under the lag rule the lagged alarms are hits, so their cells
            # leave the negatives as well as the false alarms.
            "with the lag rule, times the target": (
                round((n_alarms - lagged) / (n_standing - lagged) / rate, 3)
                if n_standing > lagged
                else None
            ),
            "hits added per 100": round(100 * lagged / hits, 2) if hits else None,
        }
    )
    return out


def site_dating_lag(site: Site) -> dict[str, Any]:
    """Year-end scoring of the 2020 watch at one site, with and without the lag rule."""
    from understory_core.alert_anatomy import site_inputs
    from understory_core.line_reading import recall_at_rate
    from understory_core.two_signal_watch import BASELINE, signal_ranks

    inputs = site_inputs(site)
    if "status" in inputs:
        return inputs
    stable, cleared, valid, score = (inputs[k] for k in ("stable", "cleared", "valid", "score"))
    prior = np.nan_to_num(read_loss_share(site, *PRIOR), nan=1.0)
    nxt = np.nan_to_num(read_loss_share(site, *NEXT), nan=0.0)
    later = np.nan_to_num(read_loss_share(site, *LATER), nan=0.0)
    with np.errstate(invalid="ignore"):
        standing = (
            valid
            & (inputs["hansen"]["treecover2000"] >= MIN_TREECOVER_FOREST)
            & (prior <= PRIOR_LOSS_SHARE)
        )
    cut_next = nxt >= MIN_LOSS_FRACTION
    cut_later = (later >= MIN_LOSS_FRACTION) & ~cut_next
    cut_split = ((nxt + later) >= MIN_LOSS_FRACTION) & ~cut_next & ~cut_later
    any_later = (nxt + later) > PRIOR_LOSS_SHARE
    grow = {s: inputs["coherence"][s] for s in GROWING}
    vh = {s: inputs["vh"][s] for s in (BASELINE, *GROWING)}
    ranks = signal_ranks(grow, vh, stable)
    out: dict[str, Any] = {"site": site.name, "rates": []}
    for rate in RATES:
        threshold, found = recall_at_rate(score[cleared], score[stable], rate)
        _, share = calibrate(score[stable], rate)
        draw = tie_draw(score.shape, share)
        flagged = flag(score, threshold, share, draw)
        classes = classify(
            first_alert_season(ranks, threshold, draw), cut_next, cut_later, any_later, cut_split
        )
        out["rates"].append(
            {
                "false alarm rate": rate,
                "2020 clearings found": round(found, 4),
                **lag_score(flagged, classes, standing, cleared, rate),
            }
        )
    return out


# Whitepaper section 4.49's table, written from dating-lag.json by render_table.
TABLE_START = "<!-- dating-lag-table:start -->"
TABLE_END = "<!-- dating-lag-table:end -->"
PLACES = {
    "amazon-para": "Pará, Brazil",
    "oregon-coast-range": "Oregon Coast Range",
    "eastern-woodland": "Virginia",
    "sumatra-riau": "Riau, Sumatra",
    "central-kalimantan": "Central Kalimantan",
    "congo-basin": "Congo basin, DR Congo",
    "bolivia-chiquitania": "Chiquitania, Bolivia",
    "alberta-boreal": "Alberta, boreal",
    "sweden-boreal": "Sweden, boreal",
    "georgia-pine": "Georgia, pine",
    "honduras-moskitia": "Mosquitia, Honduras",
    "guatemala-peten": "Petén, Guatemala",
}
OTHER_LATER = (
    "cut next year, first flagged earlier",
    "cut two or three years on",
    "cut by 2023, split across years",
    "partly lost later",
)


def _share(value: float) -> str:
    if value == 0:
        return "0 %"
    return f"{value * 100:.1f} %" if value * 100 < 1 else f"{value * 100:.0f} %"


def render_table(rows: list[dict[str, Any]]) -> str:
    """Section 4.49's table, in the whitepaper's site order, from the result rows."""
    lines = [
        "| Site | False alarms at 1 %, year-end → with the rule | The same at 0.1 % "
        "| At 0.1 %: fall alerts on 2021 loss | Other later loss | No loss through 2023 "
        "| Hits added per 100, at 0.1 % |",
        "|---|---|---|---|---|---|---|",
    ]
    by_site = {r["site"]: r for r in rows if "rates" in r}
    for name in [n for n in PLACES if n in by_site]:
        rates = {r["false alarm rate"]: r for r in by_site[name]["rates"]}
        loose, strict = rates[0.01], rates[0.001]

        def times(r: dict[str, Any]) -> str:
            with_rule = r["with the lag rule, times the target"]
            rule = "–" if with_rule is None else f"{with_rule:.2f}×"
            return f"{r['false alarms, times the target']:.2f}× → {rule}"

        share = strict["share of false alarms"]
        hits = strict["hits added per 100"]
        lines.append(
            f"| {PLACES[name]} | {times(loose)} | {times(strict)} "
            f"| {_share(share['cut next year, first flagged in the fall'])} "
            f"| {_share(sum(share[k] for k in OTHER_LATER))} "
            f"| {_share(share['no loss through 2023'])} "
            f"| {'–' if hits is None else f'{hits:.1f}'} |"
        )
    return "\n".join(lines)


def replace_table(doc: str, table: str) -> str:
    """Put ``table`` between the whitepaper's dating-lag markers."""
    start, end = doc.index(TABLE_START) + len(TABLE_START), doc.index(TABLE_END)
    return doc[:start] + "\n" + table + "\n" + doc[end:]


def main(argv: list[str] | None = None) -> int:
    """Score the 2020 watch against forest standing at the year's end, as a validator would."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.public_coherence import SITES, SOURCES

    parser = argparse.ArgumentParser(prog="understory-dating-lag", description=main.__doc__)
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    parser.add_argument("--doc", type=Path, default=Path("docs/WHITEPAPER.md"))
    parser.add_argument(
        "--sites", nargs="*", help="run only these sites and keep the others from the last run"
    )
    args = parser.parse_args(argv)
    summary = json.loads((args.dir / "summary.json").read_text())
    out = args.dir / "dating-lag.json"
    kept = {}
    if args.sites and out.exists():
        kept = {s["site"]: s for s in json.loads(out.read_text())["sites"]}
        # Rows from a run with other classes cannot be mixed with this one's.
        for name, row in kept.items():
            for rate in row.get("rates", []):
                held = set(rate.get("share of false alarms", CLASSES))
                if held != set(CLASSES):
                    raise SystemExit(
                        f"{name} in {out} was scored with other classes; rerun every site"
                    )
    rows = []
    for row in summary["sites"]:
        if args.sites and row["site"] not in args.sites:
            if row["site"] in kept:
                rows.append(kept[row["site"]])
            continue
        result = site_dating_lag(SITES[row["site"]])
        rows.append(result)
        line = [
            (
                r["false alarm rate"],
                r.get("false alarms, times the target"),
                r.get("with the lag rule, times the target"),
                r.get("hits added per 100"),
            )
            for r in result.get("rates", [])
        ]
        print(f"{row['site']:20s} {line or result.get('status')}", flush=True)
    out.write_text(
        json.dumps(
            {
                "score": "two-signal watch (section 4.17), threshold on Hansen stable forest",
                "year-end negatives": (
                    f"at least {MIN_TREECOVER_FOREST:.0f} % canopy in 2000 and under "
                    f"{PRIOR_LOSS_SHARE:.0%} of the cell lost in 2001-2020"
                ),
                "cut": f"at least {MIN_LOSS_FRACTION:.0%} of the cell lost in the period",
                "lag rule": "a fall alert on forest Hansen dates to the next year counts as a hit",
                "sites": rows,
                "sources": SOURCES,
            },
            indent=2,
        )
        + "\n"
    )
    print(f"wrote {out}")
    if args.doc.exists():
        args.doc.write_text(replace_table(args.doc.read_text(), render_table(rows)))
        print(f"wrote the table in {args.doc}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
