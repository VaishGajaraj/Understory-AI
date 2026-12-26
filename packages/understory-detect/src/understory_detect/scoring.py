"""The benchmark scoring harness.

Given any detector's output and any labeled event set, produce event-level
precision/recall/F1 (with spatial and temporal matching tolerances stated
explicitly and recorded in the report), detection latency versus event date,
detection lead versus the optical alert record, and minimum-detectable-size
curves. Every run emits a machine-readable report; published tables are
generated from these reports, never hand-assembled.
"""

from __future__ import annotations

import statistics

from pydantic import BaseModel, Field
from shapely.geometry import shape
from understory_core.geodesy import METERS_PER_DEGREE_LAT, METERS_PER_DEGREE_LON
from understory_labels.events import DisturbanceEvent

from understory_detect.interface import Detection


class MatchingTolerances(BaseModel):
    """Explicit matching rules — these numbers appear in the methodology doc."""

    max_centroid_distance_m: float = 500.0
    temporal_window_days: int = 36  # +/- 3 repeat cycles around the event window


class CalibrationBin(BaseModel):
    mean_score: float
    confirm_rate: float
    n: int


class CalibrationReport(BaseModel):
    """Is the detector's confidence honest?

    Of detections emitted at ~0.8 score, ~80% should match confirmed ground
    truth. An overconfident score is a liability — it costs a partner a wasted
    field trip. Same discipline as an honest error ellipse, new geometry.
    """

    bins: dict[str, CalibrationBin] = Field(default_factory=dict)
    expected_calibration_error: float | None = None


class BenchmarkReport(BaseModel):
    benchmark: str
    detector: str
    detector_version: str
    labels_version: str
    methodology_version: str
    tolerances: MatchingTolerances
    n_events: int
    n_detections: int
    true_positives: int
    false_positives: int
    false_negatives: int
    event_precision: float = Field(ge=0.0, le=1.0)
    event_recall: float = Field(ge=0.0, le=1.0)
    f1: float = Field(ge=0.0, le=1.0)
    median_detection_latency_days: float | None = None
    median_lead_over_optical_days: float | None = None
    n_events_with_optical_record: int = 0
    # Matched events with an optical date: the sample the lead median is over.
    n_lead_samples: int = 0
    # The leads themselves, sorted, so the kill criterion can say how sure the
    # median is (kill_criteria, intervals.median_range).
    lead_samples_days: list[int] = Field(default_factory=list)
    # Mean spatial IoU over matched pairs — reported for honesty; not a match
    # requirement in v0; IoU is reported via mean_match_iou, not gated on.
    mean_match_iou: float | None = None
    # Minimum-detectable-size curve: recall per event-area bin, over confirmed
    # labels that carry area_ha. Keys like "0-1", "1-2", "2-5", "5-20", "20+".
    recall_by_area_ha: dict[str, float] = Field(default_factory=dict)
    # How many confirmed events with an area fall in each of those bins.
    events_by_area_ha: dict[str, int] = Field(default_factory=dict)
    calibration: CalibrationReport = Field(default_factory=CalibrationReport)


def match_detections(
    detections: list[Detection],
    events: list[DisturbanceEvent],
    tolerances: MatchingTolerances,
) -> list[tuple[Detection, DisturbanceEvent]]:
    """Greedy one-to-one matching by centroid distance within the temporal window."""
    matches: list[tuple[Detection, DisturbanceEvent]] = []
    unmatched = list(events)
    for det in sorted(detections, key=lambda d: -d.score):
        det_centroid = shape(det.geometry).centroid
        best: DisturbanceEvent | None = None
        best_dist = float("inf")
        for ev in unmatched:
            if not _temporally_compatible(det, ev, tolerances.temporal_window_days):
                continue
            dist = _distance_m(det_centroid, shape(ev.geometry).centroid)
            if dist <= tolerances.max_centroid_distance_m and dist < best_dist:
                best, best_dist = ev, dist
        if best is not None:
            matches.append((det, best))
            unmatched.remove(best)
    return matches


def score(
    detections: list[Detection],
    events: list[DisturbanceEvent],
    tolerances: MatchingTolerances | None = None,
    *,
    benchmark: str,
    detector: str,
    detector_version: str,
    labels_version: str,
    methodology_version: str,
) -> BenchmarkReport:
    """Event-level scoring. Only 'confirmed' labels count as positives;
    detections matching 'rejected' labels count as false positives."""
    tolerances = tolerances or MatchingTolerances()
    confirmed = [e for e in events if e.status == "confirmed"]
    matches = match_detections(detections, confirmed, tolerances)
    tp = len(matches)
    fp = len(detections) - tp
    fn = len(confirmed) - tp
    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0

    # Latency: first anomalous pair midpoint minus event window start. Negative
    # values are possible when the window is conservative and are reported as-is.
    latencies = sorted((det.first_seen.date() - ev.date_window.start).days for det, ev in matches)
    median_latency = float(statistics.median(latencies)) if latencies else None

    # Lead over the optical alert record: positive = radar saw it first.
    with_optical = [e for e in confirmed if e.optical_alert_date is not None]
    leads = sorted(
        (ev.optical_alert_date - det.first_seen.date()).days
        for det, ev in matches
        if ev.optical_alert_date is not None
    )
    median_lead = float(statistics.median(leads)) if leads else None

    ious = [_iou(shape(det.geometry), shape(ev.geometry)) for det, ev in matches]
    mean_iou = float(sum(ious) / len(ious)) if ious else None

    return BenchmarkReport(
        benchmark=benchmark,
        detector=detector,
        detector_version=detector_version,
        labels_version=labels_version,
        methodology_version=methodology_version,
        tolerances=tolerances,
        n_events=len(confirmed),
        n_detections=len(detections),
        true_positives=tp,
        false_positives=fp,
        false_negatives=fn,
        event_precision=precision,
        event_recall=recall,
        f1=f1,
        median_detection_latency_days=median_latency,
        median_lead_over_optical_days=median_lead,
        n_events_with_optical_record=len(with_optical),
        n_lead_samples=len(leads),
        lead_samples_days=leads,
        mean_match_iou=mean_iou,
        recall_by_area_ha=_recall_by_area(confirmed, {id(ev) for _, ev in matches}),
        events_by_area_ha=_events_by_area(confirmed),
        calibration=_calibration(detections, {id(det) for det, _ in matches}),
    )


AREA_BINS_HA: list[tuple[str, float, float]] = [
    ("0-1", 0.0, 1.0),
    ("1-2", 1.0, 2.0),
    ("2-5", 2.0, 5.0),
    ("5-20", 5.0, 20.0),
    ("20+", 20.0, float("inf")),
]


def _recall_by_area(confirmed: list[DisturbanceEvent], matched_ids: set[int]) -> dict[str, float]:
    """Recall per event-area bin — the minimum-detectable-size curve.

    Bins with no labeled events are omitted rather than reported as zero.
    """
    curve: dict[str, float] = {}
    for name, lo, hi in AREA_BINS_HA:
        in_bin = [e for e in confirmed if e.area_ha is not None and lo <= e.area_ha < hi]
        if in_bin:
            hits = sum(1 for e in in_bin if id(e) in matched_ids)
            curve[name] = hits / len(in_bin)
    return curve


def _events_by_area(confirmed: list[DisturbanceEvent]) -> dict[str, int]:
    """Confirmed events with an area, counted per bin (empty bins omitted)."""
    counts: dict[str, int] = {}
    for name, lo, hi in AREA_BINS_HA:
        n = sum(1 for e in confirmed if e.area_ha is not None and lo <= e.area_ha < hi)
        if n:
            counts[name] = n
    return counts


SCORE_BINS: list[tuple[str, float, float]] = [
    ("0.0-0.2", 0.0, 0.2),
    ("0.2-0.4", 0.2, 0.4),
    ("0.4-0.6", 0.4, 0.6),
    ("0.6-0.8", 0.6, 0.8),
    ("0.8-1.0", 0.8, 1.01),  # inclusive upper edge
]


def _calibration(detections: list[Detection], matched_ids: set[int]) -> CalibrationReport:
    """Per-score-bin confirm rate and expected calibration error.

    'Confirm' here means matched to a confirmed label — on real benchmarks this
    is exactly the field-verification rate a partner experiences per score band.
    Bins with no detections are omitted.
    """
    bins: dict[str, CalibrationBin] = {}
    weighted_gap = 0.0
    total = len(detections)
    for name, lo, hi in SCORE_BINS:
        in_bin = [d for d in detections if lo <= d.score < hi]
        if not in_bin:
            continue
        mean_score = sum(d.score for d in in_bin) / len(in_bin)
        confirm_rate = sum(1 for d in in_bin if id(d) in matched_ids) / len(in_bin)
        bins[name] = CalibrationBin(
            mean_score=round(mean_score, 3),
            confirm_rate=round(confirm_rate, 3),
            n=len(in_bin),
        )
        weighted_gap += abs(mean_score - confirm_rate) * len(in_bin)
    ece = round(weighted_gap / total, 3) if total else None
    return CalibrationReport(bins=bins, expected_calibration_error=ece)


def _temporally_compatible(det: Detection, ev: DisturbanceEvent, window_days: int) -> bool:
    from datetime import timedelta

    pad = timedelta(days=window_days)
    first_seen = det.first_seen.date()
    return ev.date_window.start - pad <= first_seen <= ev.date_window.end + pad


def _distance_m(a, b) -> float:
    """Approximate great-circle distance between two lon/lat points in meters."""
    import math

    lat = math.radians((a.y + b.y) / 2)
    dx = (a.x - b.x) * METERS_PER_DEGREE_LON * math.cos(lat)
    dy = (a.y - b.y) * METERS_PER_DEGREE_LAT
    return math.hypot(dx, dy)


def _iou(a, b) -> float:
    """Polygon intersection-over-union; 0 when either geometry is empty."""
    inter = a.intersection(b).area
    union = a.union(b).area
    return float(inter / union) if union > 0 else 0.0
