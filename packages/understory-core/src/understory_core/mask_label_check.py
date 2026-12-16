"""How few labelled clearings decide whether to use the winter radar mask?

Section 4.54 found that the radar alone cannot tell whether section
4.53's mask hides the year's clearings, and suggested comparing recall
with and without the mask on a few labelled clearings. This module
measures how many it takes. At each site it runs the section 4.19 watch
on all forest and behind the 3 % winter mask, then draws ``n`` 2020
clearings at random, as a user who checked ``n`` clearings on images
would have, and decides to mask when the mask finds more of them.

The right call is the one the full set of clearings makes: mask when it
gains more than half a point of recall, do not mask when it loses more
than half a point, and either when the change is smaller. Ties in a
sample count as "do not mask". False alarms are not part of the call,
since a user checking clearings does not label stable forest.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from understory_core.public_coherence import Site

LABEL_COUNTS = (10, 25, 50, 100, 200)
DRAWS = 400
SEED = 53
MARGIN = 0.005  # half a point of recall
WATCH = "both cleaned-watch"


def right_call(gain: float, margin: float = MARGIN) -> str:
    """The call the full labels make: mask, no mask, or either."""
    if gain > margin:
        return "mask"
    if gain < -margin:
        return "no mask"
    return "either"


def call_accuracy(
    found_all: np.ndarray,
    found_masked: np.ndarray,
    counts: tuple[int, ...] = LABEL_COUNTS,
    draws: int = DRAWS,
    seed: int = SEED,
) -> dict[str, Any]:
    """Share of random label sets of each size that make the full labels' call.

    ``found_all`` and ``found_masked`` say, for every 2020 clearing, whether
    the watch found it without and with the mask.
    """
    rng = np.random.default_rng(seed)
    gain = float(found_masked.mean() - found_all.mean())
    truth = right_call(gain)
    diff = found_masked.astype(np.int8) - found_all.astype(np.int8)
    out: dict[str, Any] = {"recall gain": round(gain, 4), "right call": truth}
    for n in counts:
        if n > diff.size:
            continue
        picks = np.array([rng.choice(diff.size, n, replace=False) for _ in range(draws)])
        mask = diff[picks].sum(axis=1) > 0
        picked = mask if truth == "mask" else ~mask
        right = 1.0 if truth == "either" else float(picked.mean())
        out[f"{n} clearings"] = round(right, 3)
    return out


def site_label_check(site: Site) -> dict[str, Any]:
    """How often small label sets make the right call on the winter mask, at one site."""
    from understory_core.public_coherence import DETECTION_INTERVAL_DAYS, read_gssic
    from understory_core.radar_forest_mask import drop_most_open, openness
    from understory_core.two_signal_sequential import sequential_flags, site_signals
    from understory_core.two_signal_watch import BASELINE

    inputs = site_signals(site)
    if "status" in inputs:
        return inputs
    vh = read_gssic(site, BASELINE, "AMP", "vh")
    coherence = read_gssic(site, BASELINE, f"COH{DETECTION_INTERVAL_DAYS:02d}", "vv")
    if vh is None or coherence is None:
        return {"site": site.name, "status": "no-winter-layers"}
    signals = inputs["signals"]
    forest = inputs["forest"] & np.isfinite(vh) & np.isfinite(coherence)
    cleared = inputs["cleared"] & forest
    kept = drop_most_open(openness(vh, coherence, forest), forest, 0.03)
    found_all = sequential_flags(signals, forest)[WATCH][cleared]
    found_masked = sequential_flags(signals, kept)[WATCH][cleared]
    return {"site": site.name, "2020 clearings": int(cleared.sum())} | call_accuracy(
        found_all, found_masked
    )


def main(argv: list[str] | None = None) -> int:
    """Measure how many labelled clearings make the right call on the winter mask, per site."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.public_coherence import SITES, SOURCES

    parser = argparse.ArgumentParser(prog="understory-mask-label-check", description=main.__doc__)
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    parser.add_argument(
        "--sites", nargs="*", help="run only these sites and keep the others from the last run"
    )
    args = parser.parse_args(argv)
    summary = json.loads((args.dir / "summary.json").read_text())
    out = args.dir / "mask-label-check.json"
    kept = {}
    if args.sites and out.exists():
        kept = {s["site"]: s for s in json.loads(out.read_text())["sites"]}
    rows = []
    for row in summary["sites"]:
        if args.sites and row["site"] not in args.sites:
            if row["site"] in kept:
                rows.append(kept[row["site"]])
            continue
        result = site_label_check(SITES[row["site"]])
        rows.append(result)
        print(f"{row['site']:20s} {result}", flush=True)
    out.write_text(
        json.dumps(
            {
                "mask": "the 3 % winter radar mask of section 4.53",
                "call": "mask when a random set of labelled 2020 clearings shows the mask "
                "finding more of them; right when it matches the full labels, with changes "
                "under half a point counted as either",
                "draws": DRAWS,
                "sites": rows,
                "sources": SOURCES,
            },
            indent=2,
        )
        + "\n"
    )
    print(f"wrote {out}")
    return 0
