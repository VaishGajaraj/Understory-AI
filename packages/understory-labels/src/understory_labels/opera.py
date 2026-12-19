"""Turn OPERA DIST-ALERT-HLS alert polygons into disturbance-event records.

The polygons come from ``understory_core.opera_dist.alert_polygons`` (this
package stays free of raster dependencies, so it takes plain dicts). The
evidence reasoning mirrors the DETER importer:

- DIST-ALERT-HLS is an **institutional record** (NASA OPERA, validated against
  UMD GLAD reference data), so a *confirmed* alert supports ``confirmed``.
  First and provisional alerts are single or double optical observations and
  import as ``candidate``: a cloud shadow can produce a first detection, and
  the product itself waits for a third before confirming.
- It is **optical**, so these labels bound recall from below: events optical
  never saw are absent by construction. Any recall figure scored against them
  must say so.
- Its date is the **first anomalous observation**, which lags the event under
  cloud. The date window therefore opens ``lookback_days`` before it, and the
  date itself is recorded as ``optical_alert_date`` with the system named, so
  lead-over-optical is measured against a known comparator.

OPERA products are NASA data with no use restrictions, so derived records may
live in the CC-BY 4.0 collection; the source is still cited on every record.
Only HLS alerts become labels. DIST-ALERT-S1 is a radar product and is scored
*as a detector* (``reference-replay``), never used as ground truth for radar
detectors: that would grade radar against radar.
"""

from __future__ import annotations

import hashlib
import json
from datetime import date, timedelta
from typing import Any

from understory_labels import SCHEMA_VERSION

DEFAULT_LOOKBACK_DAYS = 30
CONFIRMED_STAGES = frozenset({"confirmed", "finished"})


def convert_alert(
    alert: dict[str, Any],
    *,
    aoi_name: str,
    biome: str,
    lookback_days: int = DEFAULT_LOOKBACK_DAYS,
) -> dict:
    """One alert polygon (``AlertPolygon`` dumped to JSON) -> event feature."""
    if alert["product"] != "HLS":
        raise ValueError(
            f"alert {alert_id(aoi_name, alert)} is DIST-ALERT-{alert['product']}; "
            "only the optical HLS product "
            "may become labels (score S1 with the reference-replay detector instead)"
        )
    first = date.fromisoformat(str(alert["first_date"]))
    last = date.fromisoformat(str(alert["last_date"]))
    stage = alert["stage"]
    status = "confirmed" if stage in CONFIRMED_STAGES else "candidate"
    tile = alert["tile"]
    granule = str(alert["granule_acquired"])[:10]
    return {
        "type": "Feature",
        "geometry": alert["geometry"],
        "properties": {
            "id": alert_id(aoi_name, alert),
            "schema_version": SCHEMA_VERSION,
            "date_window": {
                "start": (first - timedelta(days=lookback_days)).isoformat(),
                "end": last.isoformat(),
            },
            "event_class": "other",
            "status": status,
            "biome": biome,
            "evidence_source": (
                f"NASA OPERA DIST-ALERT-HLS v1, MGRS tile {tile}, granule {granule}, "
                f"status {stage}/{alert['confidence']} confidence"
            ),
            # The schema needs a positive area; a sliver clipped to nothing has none.
            **({"area_ha": alert["area_ha"]} if (alert.get("area_ha") or 0) > 0 else {}),
            "optical_alert_date": first.isoformat(),
            "notes": (
                "Imported from OPERA DIST-ALERT-HLS (optical; bounds recall from below). "
                f"date_window opens {lookback_days} days before the first anomalous "
                "observation, which lags the event under cloud. optical_alert_date "
                "is the DIST-ALERT-HLS first detection."
            ),
        },
    }


def alert_id(aoi_name: str, alert: dict[str, Any]) -> str:
    """An id that names the alert, not its place in the list.

    Built from the tile, the first date and a hash of the outline (rounded to
    about 1 m), so adding or removing other alerts never renumbers this one.
    An alert whose outline changes (it grew in a new granule, or merged with
    its copy on another tile) gets a new id, so do not key a note on the id of
    an alert that may still be growing.
    """
    rounded = json.dumps(_round_coords(alert["geometry"]), sort_keys=True)
    digest = hashlib.sha1(rounded.encode()).hexdigest()[:8]
    first = str(alert["first_date"]).replace("-", "")
    tile = str(alert["tile"]).lower().replace("+", "-")
    return f"{aoi_name}-opera-hls-{tile}-{first}-{digest}"


def _round_coords(value: Any) -> Any:
    if isinstance(value, float):
        return round(value, 5)
    if isinstance(value, list | tuple):
        return [_round_coords(v) for v in value]
    if isinstance(value, dict):
        return {k: _round_coords(v) for k, v in value.items()}
    return value


def convert_alerts(
    alerts: list[dict[str, Any]],
    *,
    aoi_name: str,
    biome: str,
    lookback_days: int = DEFAULT_LOOKBACK_DAYS,
) -> dict:
    """Alert polygons -> a schema-valid FeatureCollection, ordered by date."""
    ordered = sorted(alerts, key=lambda a: (str(a["first_date"]), str(a["tile"])))
    features = [
        convert_alert(a, aoi_name=aoi_name, biome=biome, lookback_days=lookback_days)
        for a in ordered
    ]
    # Two identical outlines on one tile and date would share an id; number the repeats.
    seen: dict[str, int] = {}
    for feature in features:
        base = feature["properties"]["id"]
        seen[base] = seen.get(base, 0) + 1
        if seen[base] > 1:
            feature["properties"]["id"] = f"{base}-{seen[base]}"
    return {"type": "FeatureCollection", "features": features}
