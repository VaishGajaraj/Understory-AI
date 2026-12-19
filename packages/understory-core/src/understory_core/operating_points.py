"""What does the watch find when false alarms must be rarer than 1 %?

Every recall in sections 4.10-4.36 is read at 1 % false alarms on stable
forest. On a 1 degree tile that is thousands of cells of standing forest
flagged in a year, and an alert system that sends someone to look, or
names a place in a report, may not be able to afford that. This module
reads the two-signal watch (section 4.17) at 1 %, 0.3 %, 0.1 % and
0.03 % false alarms and reports, for each:

- recall on 2020 clearings, with a 9 km block-bootstrap range;
- the area of stable forest flagged, in km2 for the tile; and
- the share of alerts that fall on 2020 clearing, counting only stable
  forest and 2020 clearing (other land and older loss are left out, so
  this is an upper bound on what a user would see; section 4.22 gives
  the whole-tile share at 1 %).

Point estimates count tied scores in proportion so the false-alarm rate
is exact; the ranges count a tie as not flagged, so at strict rates they
can sit slightly below the estimate.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np

from understory_core.alert_anatomy import site_inputs
from understory_core.block_bootstrap import _interval
from understory_core.finding_ranges import paired_draws
from understory_core.line_reading import recall_at_rate
from understory_core.public_coherence import TILE_PX, Site

RATES = (0.01, 0.003, 0.001, 0.0003)
EARTH_RADIUS_KM = 6371.0088


def cell_area_km2(site: Site) -> float:
    """Area of one 3-arcsecond cell at the middle of the site's tile."""
    side = math.radians(1.0 / TILE_PX) * EARTH_RADIUS_KM
    return side * side * math.cos(math.radians(site.lat_top - 0.5))


def operating_points(
    score: np.ndarray,
    positive: np.ndarray,
    negative: np.ndarray,
    *,
    cell_km2: float,
    rates: tuple[float, ...] = RATES,
    **kwargs: Any,
) -> list[dict[str, Any]]:
    """Recall, its range, false-alarm area and share of alerts on clearing at each rate."""
    pos, neg = score[positive], score[negative]
    rows = []
    for rate in rates:
        _, recall = recall_at_rate(pos, neg, rate)
        draws = paired_draws({"watch": score}, positive, negative, rate=rate, **kwargs)
        found = recall * pos.size
        # Exact in-sample: the threshold is a sample value and ties are shared.
        false = rate * neg.size
        rows.append(
            {
                "false alarm rate": rate,
                "recall": round(recall, 4),
                "recall range": _interval(list(draws["watch"])),
                "stable forest flagged (km2)": round(false * cell_km2, 1),
                "clearing found (km2)": round(found * cell_km2, 1),
                "share of alerts on 2020 clearing": round(found / (found + false), 4),
            }
        )
    return rows


def site_operating_points(site: Site) -> dict[str, Any]:
    """The two-signal watch at stricter false-alarm rates at one site."""
    inputs = site_inputs(site)
    if "status" in inputs:
        return inputs
    stable, cleared = inputs["stable"], inputs["cleared"]
    area = cell_area_km2(site)
    return {
        "site": site.name,
        "n cleared": int(cleared.sum()),
        "n stable forest": int(stable.sum()),
        "cell area (km2)": round(area, 5),
        "points": operating_points(inputs["score"], cleared, stable, cell_km2=area),
    }


def main(argv: list[str] | None = None) -> int:
    """The two-signal watch read at 1 %, 0.3 %, 0.1 % and 0.03 % false alarms."""
    import argparse
    import json
    from pathlib import Path

    from understory_core.block_bootstrap import REPLICATES
    from understory_core.finding_ranges import BLOCK_SIZE
    from understory_core.public_coherence import SITES, SOURCES

    parser = argparse.ArgumentParser(prog="understory-operating-points", description=main.__doc__)
    parser.add_argument("--dir", type=Path, default=Path("results/public-coherence"))
    args = parser.parse_args(argv)
    summary = json.loads((args.dir / "summary.json").read_text())
    rows = []
    for row in summary["sites"]:
        result = site_operating_points(SITES[row["site"]])
        rows.append(result)
        line = [
            (
                p["false alarm rate"],
                p["recall"],
                p["recall range"],
                p["share of alerts on 2020 clearing"],
            )
            for p in result.get("points", [])
        ]
        print(f"{row['site']:20s} {line or result.get('status')}", flush=True)
    out = args.dir / "operating-points.json"
    out.write_text(
        json.dumps(
            {
                "score": "two-signal watch (section 4.17)",
                "false alarm rates": list(RATES),
                "replicates": REPLICATES,
                "block size (cells)": BLOCK_SIZE,
                "cell": "3 arcseconds, about 90 m",
                "share of alerts": "among stable forest and 2020 clearing only",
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
