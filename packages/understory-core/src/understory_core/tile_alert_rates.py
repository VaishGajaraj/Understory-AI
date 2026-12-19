"""How reliable are the watch's alerts across a whole tile at stricter rates?

Section 4.37 counted the share of alerts on 2020 clearing among stable
forest and 2020 clearing only, an upper bound. Section 4.22 counted it
across every cell of a tile, at 1 % false alarms only, and found that a
forest mask and dropping cells already open in winter are what make the
alerts usable. This module joins the two: for each false-alarm rate of
section 4.37 it sets the two-signal watch's threshold on stable forest,
flags every cell with data, and reports, with no mask and with the
section 4.22 mask, the share of alerts on 2020 loss, the share of 2020
clearings found and the share of the watched area flagged.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from understory_core.alert_anatomy import (
    categorize,
    forest_mask,
    read_loss_shares,
    site_inputs,
    where_alerts_land,
)
from understory_core.line_reading import recall_at_rate
from understory_core.miss_anatomy import opened_early
from understory_core.operating_points import RATES
from understory_core.public_coherence import Site, read_worldcover
from understory_core.thresholds import calibrate, flag
from understory_core.two_signal_watch import BASELINE

NO_MASK = "all alerts"
MASKED = "forest mask, dropping cells open in winter"


def rate_rows(
    score: np.ndarray,
    stable: np.ndarray,
    cleared: np.ndarray,
    valid: np.ndarray,
    parts: dict[str, np.ndarray],
    keep: np.ndarray,
    rates: tuple[float, ...] = RATES,
) -> list[dict[str, Any]]:
    """For each rate, where the alerts land with no mask and inside ``keep``."""
    rows = []
    for rate in rates:
        threshold, _ = recall_at_rate(score[cleared], score[stable], rate)
        flagged = flag(score, threshold, calibrate(score[stable], rate)[1]) & valid
        row: dict[str, Any] = {"false alarm rate": rate}
        for name, alerts in ((NO_MASK, flagged), (MASKED, flagged & keep)):
            landed = where_alerts_land(alerts, parts, valid)
            row[name] = {
                "2020 clearings found": round(float(alerts[cleared].mean()), 4),
                "share of alerts on 2020 loss": landed["share of alerts on 2020 loss"],
                "share of area flagged": landed["share of area flagged"],
                "alerts": landed["alerts"],
            }
        rows.append(row)
    return rows


def site_rates(site: Site) -> dict[str, Any]:
    """Whole-tile alert reliability at each false-alarm rate at one site."""
    inputs = site_inputs(site)
    if "status" in inputs:
        return inputs
    hansen, masks, coherence, vh = (inputs[k] for k in ("hansen", "masks", "coherence", "vh"))
    valid, stable, cleared, score = (inputs[k] for k in ("valid", "stable", "cleared", "score"))
    shares = read_loss_shares(site)
    parts = categorize(hansen, masks, shares, read_worldcover(site))
    keep = forest_mask(hansen, shares) & ~opened_early(coherence[BASELINE], vh[BASELINE], stable)
    return {
        "site": site.name,
        "rates": rate_rows(score, stable, cleared, valid, parts, keep),
    }


def main(argv: list[str] | None = None) -> int:
    """Whole-tile share of the watch's alerts on 2020 loss at each false-alarm rate."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.public_coherence import SITES, SOURCES

    parser = argparse.ArgumentParser(prog="understory-tile-alert-rates", description=main.__doc__)
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    args = parser.parse_args(argv)
    summary = json.loads((args.dir / "summary.json").read_text())
    rows = []
    for row in summary["sites"]:
        result = site_rates(SITES[row["site"]])
        rows.append(result)
        line = [
            (
                r["false alarm rate"],
                r[NO_MASK]["share of alerts on 2020 loss"],
                r[MASKED]["share of alerts on 2020 loss"],
                r[MASKED]["2020 clearings found"],
            )
            for r in result.get("rates", [])
        ]
        print(f"{row['site']:20s} {line or result.get('status')}", flush=True)
    out = args.dir / "tile-alert-rates.json"
    out.write_text(
        json.dumps(
            {
                "score": "two-signal watch (section 4.17)",
                "false alarm rates": list(RATES),
                "mask": MASKED + " (section 4.22)",
                "2020 loss": "2020 clearing and other 2020 loss",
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
