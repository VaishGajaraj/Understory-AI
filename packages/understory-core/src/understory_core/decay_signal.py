"""Does the fitted decay time add to the two-signal watch?

Section 4.31 found that the time constant ``tau`` of the exponential decay
fitted to a season's coherence at several intervals finds more of Riau's
2020 clearings than 12-day coherence does (40 % against 28 %). A 12-day
mission has the pairs to fit it: within one season it collects 12, 24, 36
and 48-day pairs. This module adds ``tau`` as a third signal to the watch
of section 4.17: for March–May, June–August and September–November, each
cell's ``tau`` is ranked against that season's stable forest, and the
watch keeps each cell's highest rank over the seasons and signals. Every
score is set at 1 % false alarms on stable forest, so the extra signal
pays for itself in false alarms.

The comparison is on the cells where every layer, ``tau`` included, has a
value, and the gain over the two-signal watch comes with a 95 % range from
the 9 km block bootstrap of section 4.32, scored on the same draws.
"""

from __future__ import annotations

import warnings
from typing import Any

import numpy as np

from understory_core.alert_anatomy import site_inputs
from understory_core.block_bootstrap import bootstrap, point
from understory_core.public_coherence import Site, read_gssic
from understory_core.season_watch import stable_rank
from understory_core.two_signal_watch import BASELINE, GROWING

BLOCK = 100  # cells, about 9 km (section 4.32)
TWO = "two-signal watch"
THREE = "two-signal watch with tau"
TAU = "tau watch"


def _peak(layers: list[np.ndarray]) -> np.ndarray:
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", category=RuntimeWarning)
        return np.nanmax(np.stack(layers), axis=0)


def decay_scores(
    coherence: dict[str, np.ndarray],
    vh: dict[str, np.ndarray],
    tau: dict[str, np.ndarray],
    stable: np.ndarray,
) -> dict[str, np.ndarray]:
    """The two-signal watch, the tau watch, and the watch over all three signals."""
    coh = [stable_rank(coherence[s], stable) for s in GROWING]
    drop = [stable_rank(vh[BASELINE] - vh[s], stable) for s in GROWING]
    decay = [stable_rank(tau[s], stable) for s in GROWING]
    return {TWO: _peak(coh + drop), TAU: _peak(decay), THREE: _peak(coh + drop + decay)}


def decay_inputs(site: Site, *, pol: str = "vv") -> dict[str, Any]:
    """The watch's inputs plus each growing season's tau, on cells where all have values."""
    inputs = site_inputs(site)
    if "status" in inputs:
        return inputs
    tau: dict[str, np.ndarray] = {}
    for s in GROWING:
        layer = read_gssic(site, s, "tau", pol)
        if layer is None:
            return {"site": site.name, "status": f"no-tau-{s}"}
        tau[s] = layer
    valid = inputs["valid"].copy()
    for layer in tau.values():
        valid &= np.isfinite(layer)
    return {
        **inputs,
        "tau": tau,
        "valid": valid,
        "stable": inputs["stable"] & valid,
        "cleared": inputs["cleared"] & valid,
    }


def site_decay(site: Site, *, pol: str = "vv") -> dict[str, Any]:
    """Recall at 1 % false alarms with and without tau, and the paired gain's range."""
    inputs = decay_inputs(site, pol=pol)
    if "status" in inputs:
        return inputs
    stable, cleared = inputs["stable"], inputs["cleared"]
    scores = decay_scores(inputs["coherence"], inputs["vh"], inputs["tau"], stable)
    estimate = point(scores, cleared, stable)
    paired = bootstrap({TWO: scores[TWO], THREE: scores[THREE]}, cleared, stable, size=BLOCK)
    return {
        "site": site.name,
        "n cleared": int(cleared.sum()),
        "n stable forest": int(stable.sum()),
        "estimate": estimate,
        "9 km block ranges": paired,
    }


def main(argv: list[str] | None = None) -> int:
    """Whether the fitted decay time adds to the two-signal watch, with block-bootstrap ranges."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.miss_anatomy import FALSE_ALARM_RATE
    from understory_core.public_coherence import DETECTION_INTERVAL_DAYS, SITES, SOURCES

    parser = argparse.ArgumentParser(prog="understory-decay-signal", description=main.__doc__)
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    args = parser.parse_args(argv)
    summary = json.loads((args.dir / "summary.json").read_text())
    rows = []
    for row in summary["sites"]:
        result = site_decay(SITES[row["site"]])
        rows.append(result)
        est = result.get("estimate", {})
        gain = result.get("9 km block ranges", {}).get(f"{THREE} minus {TWO}, recall")
        recalls = {k: v["recall at 1 %"] for k, v in est.items()}
        print(f"{row['site']:20s} {recalls} gain {gain}", flush=True)
    out = args.dir / "decay-signal.json"
    out.write_text(
        json.dumps(
            {
                "interval_days": DETECTION_INTERVAL_DAYS,
                "false_alarm_rate": FALSE_ALARM_RATE,
                "seasons": list(GROWING),
                "block size (cells)": BLOCK,
                "sites": rows,
                "sources": SOURCES,
            },
            indent=2,
        )
        + "\n"
    )
    print(f"wrote {out}")
    return 0
