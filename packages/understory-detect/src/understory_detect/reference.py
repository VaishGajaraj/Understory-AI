"""``reference-replay``: score a published alert product through the harness.

Operational alert products publish their own validation, on their own
samples, with their own matching rules. Replaying one as a detector puts it on
exactly the footing of the L-band detectors: same labels, same matching
tolerances, same latency and lead metrics, same calibration table. The first
product wired in is OPERA DIST-ALERT-S1 (C-band backscatter change), the
nearest operational comparator for a radar forest-disturbance alert.

The coherence stack supplies only the AOI and the time span; the alerts come
from the product's own GeoTIFF layers (``understory_core.opera_dist``). The
detection date is the product's first-detection date, so detection latency is
the product's latency, not a re-derived one.

Scores are an ordinal of the product's own status (stage x confidence). They
are not calibrated probabilities, and the report's calibration table is where
that shows.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime, time, timedelta
from pathlib import Path
from typing import Literal

import numpy as np
from pydantic import BaseModel, Field
from understory_core.opera_dist import (
    LAYERS,
    STAGE_DETECTIONS,
    AlertPolicy,
    AlertPolygon,
    alert_polygons,
    merge_across_tiles,
    parse_granule_name,
    read_dist_raster,
)
from understory_core.stack import CoherenceStack

from understory_detect.interface import Detection

logger = logging.getLogger(__name__)

ORDINAL_SCORE: dict[tuple[str, str], float] = {
    ("first", "low"): 0.3,
    ("first", "high"): 0.45,
    ("provisional", "low"): 0.5,
    ("provisional", "high"): 0.65,
    ("confirmed", "low"): 0.75,
    ("finished", "low"): 0.75,
    ("confirmed", "high"): 0.9,
    ("finished", "high"): 0.9,
}


class ReferenceReplayConfig(BaseModel):
    product: Literal["S1", "HLS"] = "S1"
    # Directory holding the product's STATUS and DATE layer GeoTIFFs. A relative
    # path in a benchmark config resolves against the config file's directory.
    granule_dir: Path
    policy: AlertPolicy = Field(default_factory=AlertPolicy)
    # Alerts first detected this long after the last coherence pair still count:
    # the comparison is over the same period, not the same instant.
    trailing_days: int = Field(12, ge=0)


def find_granules(directory: Path, product: str) -> list[tuple[Path, Path]]:
    """Pair every STATUS layer with its DATE layer; the latest granule per tile.

    DIST-ALERT layers are cumulative over the confirmation window, so the
    newest granule of a tile already carries every earlier alert. Using all of
    them would count each alert once per acquisition.
    """
    status_layer, date_layer = LAYERS[product]  # type: ignore[index]
    latest: dict[str, tuple[datetime, Path, Path]] = {}
    for status_path in sorted(directory.glob(f"*DIST-ALERT-{product}*_{status_layer}.tif")):
        name = parse_granule_name(status_path)
        date_path = status_path.with_name(
            status_path.name.replace(f"_{status_layer}.tif", f"_{date_layer}.tif")
        )
        if not date_path.exists():
            raise FileNotFoundError(f"{status_path.name} has no matching {date_layer} layer")
        if name.tile not in latest or name.acquired > latest[name.tile][0]:
            latest[name.tile] = (name.acquired, status_path, date_path)
    return [(s, d) for _, s, d in sorted(latest.values(), key=lambda v: v[1].name)]


class ReferenceReplayDetector:
    name = "reference-replay"
    version = "0.1.0"

    def __init__(self, config: ReferenceReplayConfig):
        self.config = config
        self.diagnostics = None
        self.alerts: list[AlertPolygon] = []

    def detect(self, stack: CoherenceStack) -> list[Detection]:
        times = stack.coherence["time"].values
        start = _to_date(times.min())
        end = _to_date(times.max()) + timedelta(days=self.config.trailing_days)
        granules = find_granules(self.config.granule_dir, self.config.product)
        if not granules:
            raise FileNotFoundError(
                f"no DIST-ALERT-{self.config.product} layers in {self.config.granule_dir} "
                "(see scripts/fetch_opera_dist.py)"
            )
        polygons: list[AlertPolygon] = []
        for status_path, date_path in granules:
            raster = read_dist_raster(status_path, date_path)
            polygons += alert_polygons(
                raster, self.config.policy, clip_to=stack.aoi.shape, window=(start, end)
            )
        self.alerts = merge_across_tiles(polygons, self.config.policy.date_gap_days)
        logger.info(
            "reference-replay: %d alert polygons from %d tile(s), %s to %s",
            len(self.alerts),
            len(granules),
            start,
            end,
        )
        return [_as_detection(i, alert) for i, alert in enumerate(self.alerts)]


def _to_date(value: np.datetime64):
    return datetime.fromtimestamp(value.astype("datetime64[s]").astype(int), tz=UTC).date()


def _as_detection(index: int, alert: AlertPolygon) -> Detection:
    return Detection(
        id=f"ref-{alert.product.lower()}-{index:05d}",
        geometry=alert.geometry,
        first_seen=datetime.combine(alert.first_date, time(12)),
        last_seen=datetime.combine(alert.last_date, time(12)),
        score=ORDINAL_SCORE[(alert.stage, alert.confidence)],
        persistence_passes=STAGE_DETECTIONS[alert.stage],
        area_ha=alert.area_ha,
    )
