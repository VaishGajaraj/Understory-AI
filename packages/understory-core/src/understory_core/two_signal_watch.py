"""Watch coherence and backscatter together, with nothing fitted.

Section 4.5 of the whitepaper found that backscatter finds clearings that
coherence misses (fire and conversion in Bolivia's dry forest) and the
other way round (conifer clear-cuts), using a model fitted on labels.
Section 4.10 found that watching every season beats reading the year's
end. This module joins the two without fitting anything, so nothing has
to carry from one forest to another but the rule itself:

1. for March-May, June-August and September-November, rank each cell's
   12-day VV coherence, and its drop in VH backscatter since
   December-February, against that season's stable forest;
2. take each cell's highest rank over the seasons, for one signal or both;
3. set every score's threshold on stable forest at exactly 1 % false
   alarms, so a score that looks more often pays for it.

Recall is for all closed-forest cells cleared only in 2020.
"""

from __future__ import annotations

import warnings
from typing import Any

import numpy as np

from understory_core.line_reading import recall_at_rate
from understory_core.public_coherence import (
    CLEARING,
    DETECTION_INTERVAL_DAYS,
    MIN_DETECTION_CELLS,
    STABLE,
    Site,
    loss_history_masks,
    read_gssic,
    read_hansen,
)
from understory_core.season_watch import stable_rank

FALSE_ALARM_RATE = 0.01
GROWING = ("spring", "summer", "fall")
CUT_LATER = "forest-cut-later"
BASELINE = "winter"


def signal_ranks(
    coherence: dict[str, np.ndarray],
    vh: dict[str, np.ndarray],
    stable: np.ndarray,
    vv: dict[str, np.ndarray] | None = None,
) -> dict[str, np.ndarray]:
    """Per-season ranks against stable forest: coherence, VH drop and, if given, VV drop."""
    ranks: dict[str, np.ndarray] = {}
    for s in GROWING:
        ranks[f"coherence {s}"] = stable_rank(coherence[s], stable)
        ranks[f"vh-drop {s}"] = stable_rank(vh[BASELINE] - vh[s], stable)
        if vv is not None:
            ranks[f"vv-drop {s}"] = stable_rank(vv[BASELINE] - vv[s], stable)
    return ranks


def watch_scores(ranks: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
    """Year-end and season-watch scores for each signal and for both together."""

    def peak(keys: list[str]) -> np.ndarray:
        with warnings.catch_warnings():
            warnings.filterwarnings("ignore", category=RuntimeWarning)
            return np.nanmax(np.stack([ranks[k] for k in keys]), axis=0)

    coherence = [f"coherence {s}" for s in GROWING]
    vh_drop = [f"vh-drop {s}" for s in GROWING]
    scores = {
        "coherence year-end": ranks["coherence fall"],
        "vh-drop year-end": ranks["vh-drop fall"],
        "both year-end": peak(["coherence fall", "vh-drop fall"]),
        "coherence watch": peak(coherence),
        "vh-drop watch": peak(vh_drop),
        "both watch": peak(coherence + vh_drop),
    }
    if "vv-drop fall" in ranks:
        vv_drop = [f"vv-drop {s}" for s in GROWING]
        scores["vv-drop watch"] = peak(vv_drop)
        scores["three watch"] = peak(coherence + vh_drop + vv_drop)
    return scores


def compare(
    scores: dict[str, np.ndarray],
    stable: np.ndarray,
    cleared: np.ndarray,
    valid: np.ndarray,
    *,
    control: np.ndarray | None = None,
    rate: float = FALSE_ALARM_RATE,
) -> dict[str, Any]:
    """Recall of every score at the same false-alarm rate on the same valid cells.

    ``control`` marks forest cleared only after the coherence year; its
    flagged share should sit near the false-alarm rate if a score answers
    to clearing and not to whatever makes a place likely to be cleared.
    """
    negative, positive = stable & valid, cleared & valid
    if negative.sum() < MIN_DETECTION_CELLS or positive.sum() < MIN_DETECTION_CELLS:
        return {"status": "too-few-cells"}
    out: dict[str, Any] = {"n_cleared": int(positive.sum()), "n_stable": int(negative.sum())}
    ctrl = control & valid if control is not None else None
    if ctrl is not None:
        out["n_control"] = int(ctrl.sum())
    for name, score in scores.items():
        _, recall = recall_at_rate(score[positive], score[negative], rate)
        out[name] = round(recall, 4)
        if ctrl is not None and ctrl.sum() >= MIN_DETECTION_CELLS:
            _, flagged = recall_at_rate(score[ctrl], score[negative], rate)
            out[f"{name} control"] = round(flagged, 4)
    return out


def site_two_signal(site: Site) -> dict[str, Any]:
    """Read one site's coherence and VH backscatter and compare the scores."""
    masks = loss_history_masks(read_hansen(site))
    coherence: dict[str, np.ndarray] = {}
    vh: dict[str, np.ndarray] = {}
    vv: dict[str, np.ndarray] = {}
    for s in GROWING:
        layer = read_gssic(site, s, f"COH{DETECTION_INTERVAL_DAYS:02d}", "vv")
        if layer is None:
            return {"site": site.name, "status": f"no-coherence-{s}"}
        coherence[s] = layer
    for s in (BASELINE, *GROWING):
        layer = read_gssic(site, s, "AMP", "vh")
        if layer is None:
            return {"site": site.name, "status": f"no-vh-{s}"}
        vh[s] = layer
        layer = read_gssic(site, s, "AMP", "vv")
        if layer is None:
            return {"site": site.name, "status": f"no-vv-{s}"}
        vv[s] = layer
    valid = np.ones(masks[STABLE].shape, bool)
    for layer in (*coherence.values(), *vh.values(), *vv.values()):
        valid &= np.isfinite(layer)
    ranks = signal_ranks(coherence, vh, masks[STABLE] & valid, vv)
    return {
        "site": site.name,
        **compare(
            {**ranks, **watch_scores(ranks)},
            masks[STABLE],
            masks[CLEARING],
            valid,
            control=masks.get(CUT_LATER),
        ),
    }


def main(argv: list[str] | None = None) -> int:
    """Compare coherence, VH drop and both, at year-end and as a season watch, at every site."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.public_coherence import SITES, SOURCES

    parser = argparse.ArgumentParser(prog="understory-two-signal-watch", description=main.__doc__)
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    args = parser.parse_args(argv)
    summary = json.loads((args.dir / "summary.json").read_text())
    rows = []
    for row in summary["sites"]:
        result = site_two_signal(SITES[row["site"]])
        rows.append(result)
        print(
            f"{row['site']:20s} "
            + " ".join(
                f"{k}={v}"
                for k, v in result.items()
                if k.endswith("watch") or k.endswith("watch control")
            )
        )
    out = args.dir / "two-signal-watch.json"
    out.write_text(
        json.dumps(
            {
                "interval_days": DETECTION_INTERVAL_DAYS,
                "target_false_alarm_rate": FALSE_ALARM_RATE,
                "signals": {
                    "coherence": "12-day VV coherence, ranked against the season's stable forest",
                    "vh-drop": "VH backscatter drop since Dec-Feb (dB), ranked the same way",
                    "vv-drop": "VV backscatter drop since Dec-Feb (dB), ranked the same way",
                },
                "negative": STABLE,
                "positive": CLEARING,
                "control": CUT_LATER,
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
