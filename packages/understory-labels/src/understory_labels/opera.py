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
    index: int,
    lookback_days: int = DEFAULT_LOOKBACK_DAYS,
) -> dict:
    """One alert polygon (``AlertPolygon`` dumped to JSON) -> event feature."""
    if alert["product"] != "HLS":
        raise ValueError(
            f"alert {index} is DIST-ALERT-{alert['product']}; only the optical HLS product "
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
            "id": f"{aoi_name}-opera-hls-{index:05d}",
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
            "area_ha": alert["area_ha"],
            "optical_alert_date": first.isoformat(),
            "notes": (
                "Imported from OPERA DIST-ALERT-HLS (optical; bounds recall from below). "
                f"date_window opens {lookback_days} days before the first anomalous "
                "observation, which lags the event under cloud. optical_alert_date "
                "is the DIST-ALERT-HLS first detection."
            ),
        },
    }


def convert_alerts(
    alerts: list[dict[str, Any]],
    *,
    aoi_name: str,
    biome: str,
    lookback_days: int = DEFAULT_LOOKBACK_DAYS,
) -> dict:
    """Alert polygons -> a schema-valid FeatureCollection, ordered by date."""
    ordered = sorted(alerts, key=lambda a: (str(a["first_date"]), str(a["tile"])))
    return {
        "type": "FeatureCollection",
        "features": [
            convert_alert(a, aoi_name=aoi_name, biome=biome, index=i, lookback_days=lookback_days)
            for i, a in enumerate(ordered)
        ],
    }
