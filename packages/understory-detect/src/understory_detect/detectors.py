"""Built-in detectors and the registry the CLI resolves names against.

The v0 detector is the legible reference method: statistical baseline plus
persistence, clustering, and geometry filters. Competing detectors implement
the same ``Detector`` protocol and register here (or are passed directly to
the scoring harness).
"""

from __future__ import annotations

import logging
import warnings
from typing import Literal

import numpy as np
import xarray as xr
from pydantic import BaseModel, Field
from understory_core.decorrelation import DEFAULT_CLASS
from understory_core.priors import PriorSet, builtin_priors, load_priors
from understory_core.stack import CoherenceStack

from understory_detect.baseline import BaselineConfig, anomaly_candidates, anomaly_deficit
from understory_detect.events import extract_events
from understory_detect.filters import (
    FilterConfig,
    bridge_gaps,
    cluster_filter,
    persistence_filter,
    scene_guard,
    scored_per_pass,
)
from understory_detect.interface import Detection
from understory_detect.physics import pair_factors_from_attrs, physics_parts, resolve_looks
from understory_detect.reference import ReferenceReplayConfig, ReferenceReplayDetector

logger = logging.getLogger(__name__)

DEFAULT_ENVIRONMENTAL_SIGMA = 0.03


class V0Config(BaseModel):
    baseline: BaselineConfig = BaselineConfig()
    filters: FilterConfig = FilterConfig()


class V0FilterDetector:
    """Baseline anomaly -> persistence -> clustering -> geometry."""

    name = "v0-filters"
    version = "0.1.0"

    def __init__(self, config: V0Config | None = None):
        self.config = config or V0Config()
        self.diagnostics: DetectionDiagnostics | None = None

    def detect(self, stack: CoherenceStack) -> list[Detection]:
        cfg = self.config
        # Eager per-tile computation: tiles are sized to fit in memory upstream,
        # and eager numpy keeps the early-history all-NaN median warnings
        # suppressible here instead of leaking from a lazy dask graph.
        coherence = stack.coherence.load()
        with warnings.catch_warnings():
            warnings.filterwarnings("ignore", message="All-NaN slice encountered")
            deficit = anomaly_deficit(coherence, cfg.baseline)
        candidates = anomaly_candidates(deficit, cfg.baseline)
        detections, self.diagnostics = filter_and_extract(
            stack, candidates, deficit, cfg.filters, name=self.name
        )
        return detections


class V1Config(BaseModel):
    """Configuration of the physics-normalized detector.

    ``baseline`` reuses the v0 window/history/threshold knobs so the two
    detectors are compared at the same history depth and the same sigma
    threshold; only the statistic differs.
    """

    baseline: BaselineConfig = BaselineConfig()
    filters: FilterConfig = FilterConfig()
    # Prior class for the temporal-decorrelation constant (see
    # understory_core.decorrelation.CLASS_PRIORS). One class per stack until
    # per-pixel land cover travels with stacks.
    land_cover_class: str = DEFAULT_CLASS
    # A prior set re-fit from a real stack (understory-priors fit). Unset =
    # the built-in literature priors. Its version is recorded in every report.
    priors: str | None = None
    # Unset = the prior set's measured value, else 0.03.
    environmental_sigma: float | None = Field(default=None, gt=0.0)
    # Only for stacks that cannot carry a measurement. A real stack's
    # looks_effective attribute always wins, and a stack with neither is an
    # error: substituting nominal looks would overstate every z-score.
    looks_effective: float | None = Field(default=None, gt=1.0)
    # Which side of the prediction counts as a change. "loss" (the default,
    # unchanged from 0.1.0) flags coherence below the prediction. "gain" flags
    # coherence above it. "both" flags either. Real Sentinel-1 data show
    # clearings raising coherence where forest already sits near the estimator
    # floor (results/public-coherence), which a loss-only statistic cannot see.
    direction: Literal["loss", "gain", "both"] = "loss"


class V1PhysicsDetector:
    """Physics-normalized residual -> the same persistence/cluster/geometry filters.

    See ``understory_detect.physics`` for the statistic. Everything after the
    candidate mask is shared with v0 so a head-to-head comparison isolates the
    detection statistic.
    """

    name = "v1-physics"
    version = "0.2.0"

    def __init__(self, config: V1Config | None = None):
        self.config = config or V1Config()
        self.priors: PriorSet = (
            load_priors(self.config.priors) if self.config.priors else builtin_priors()
        )
        self.diagnostics: DetectionDiagnostics | None = None

    @property
    def environmental_sigma(self) -> float:
        if self.config.environmental_sigma is not None:
            return self.config.environmental_sigma
        if self.priors.environmental_sigma is not None:
            if self.priors.environmental_sigma <= 0:
                raise ValueError(
                    f"prior set {self.priors.version} has environmental_sigma "
                    f"{self.priors.environmental_sigma}; it must be positive"
                )
            return self.priors.environmental_sigma
        return DEFAULT_ENVIRONMENTAL_SIGMA

    def residual(self, stack: CoherenceStack, *, keep_predicted: bool = False) -> xr.Dataset:
        """The residual ``z`` (and optionally ``predicted``) this detector scores."""
        cfg = self.config
        coherence = stack.coherence.load()
        factors = pair_factors_from_attrs(
            stack.dataset.attrs,
            coherence.sizes["time"],
            cfg.land_cover_class,
            tau_days=self.priors.prior(cfg.land_cover_class).tau_days,
        )
        looks = resolve_looks(stack.dataset.attrs, cfg.looks_effective)
        with warnings.catch_warnings():
            warnings.filterwarnings("ignore", message="All-NaN slice encountered")
            return physics_parts(
                coherence,
                factors,
                cfg.baseline,
                looks_effective=looks,
                environmental_sigma=self.environmental_sigma,
                keep_predicted=keep_predicted,
            )

    def detect(self, stack: CoherenceStack) -> list[Detection]:
        cfg = self.config
        z = self.residual(stack)["z"]
        skipped = list(z.attrs.get("skipped_passes", []))
        if skipped:
            # A pass that could not be scored is no observation, not a clean
            # one: take it out of the series so persistence steps over it
            # rather than restarting its count there.
            keep = [str(t)[:10] not in skipped for t in z["time"].values]
            z = z.isel(time=np.flatnonzero(keep))
            stack = CoherenceStack(stack.dataset.isel(time=np.flatnonzero(keep)), stack.aoi)
        depth = signed_depth(z, cfg.direction)
        candidates = (depth > cfg.baseline.anomaly_sigma).fillna(False)
        detections, diagnostics = filter_and_extract(
            stack, candidates, depth, cfg.filters, name=self.name
        )
        self.diagnostics = diagnostics.model_copy(
            update={
                "priors_version": self.priors.version,
                "environmental_sigma": self.environmental_sigma,
                "direction": cfg.direction,
                "skipped_passes": skipped,
            }
        )
        return detections


def signed_depth(z: xr.DataArray, direction: str) -> xr.DataArray:
    """The residual turned into a depth that is positive for the change being sought.

    ``z`` is positive when coherence is below the prediction. For "gain" the
    sign flips; for "both" the magnitude counts, so a pixel that drops and a
    pixel that rises by the same number of sigmas score the same.
    """
    if direction == "loss":
        return z
    if direction == "gain":
        return -z
    if direction == "both":
        return abs(z)
    raise ValueError(f"unknown direction '{direction}' (loss, gain or both)")


class DetectionDiagnostics(BaseModel):
    """What the filters did on the last run — reported, never silently dropped.

    ``suppressed_passes`` are whole passes the scene guard discarded as
    environmental. A detector that loses passes on pair geometry rather than on
    weather is losing real observations, and a benchmark report has to show it.
    """

    n_passes: int
    suppressed_passes: list[str]
    candidate_fraction_by_pass: list[float]
    # v1-physics only: the prior set and environmental term the statistic used.
    priors_version: str | None = None
    environmental_sigma: float | None = None
    direction: str | None = None
    # v1-physics only: passes at or past the critical baseline, left out of
    # the series because their decorrelation budget is zero.
    skipped_passes: list[str] = []

    model_config = {"frozen": True}


def filter_and_extract(
    stack: CoherenceStack,
    candidates: xr.DataArray,
    depth: xr.DataArray,
    filters: FilterConfig,
    *,
    name: str,
) -> tuple[list[Detection], DetectionDiagnostics]:
    """Validity mask -> scene guard -> persistence -> clustering -> events.

    ``depth`` is the detector's anomaly statistic in sigmas, positive in the
    direction the detector looks for (for v0 and loss-only v1, less coherent
    than expected); it sets each event's score.
    """
    # Optional forest/terrain validity mask joined at stack-build time.
    valid = stack.valid.load() if stack.valid is not None else None
    if valid is not None:
        candidates = candidates.where(valid, other=False)
    scored = depth.notnull()
    n_scored = scored_per_pass(
        candidates, valid, scored, min_scored_share=filters.guard_min_scored_share
    )
    fractions = (candidates.sum(("y", "x")) / n_scored.where(n_scored > 0)).fillna(0.0).values

    candidates, suppressed = scene_guard(
        candidates,
        filters.max_scene_fraction,
        valid=valid,
        scored=scored,
        min_scored_share=filters.guard_min_scored_share,
    )
    if suppressed:
        logger.warning(
            "%s: scene guard suppressed %d pass(es) as environmental: %s",
            name,
            len(suppressed),
            ", ".join(suppressed),
        )

    persistent = persistence_filter(candidates, filters.min_persistence_pairs)
    bridged = bridge_gaps(persistent, filters.bridge_pixels)
    # Closing can fill masked pixels (a river, a non-forest strip) between two
    # pieces of one road. They stay for connectivity, so the road is one event,
    # but extract_events leaves them out of its area.
    clustered = cluster_filter(bridged, filters.min_cluster_pixels)

    events = extract_events(
        clustered,
        depth,
        id_prefix=f"{name}-{stack.aoi.name}",
        crs=stack.crs,
        valid=np.asarray(valid.values, bool) if valid is not None else None,
    )
    detections = [
        Detection(
            id=e["id"],
            geometry=e["geometry"],
            first_seen=e["first_seen"],
            last_seen=e["last_seen"],
            score=e["score"],
            persistence_passes=e["persistence_passes"],
            area_ha=e["area_ha"],
        )
        for e in events
        if e["linearity"] >= filters.min_linearity
    ]
    diagnostics = DetectionDiagnostics(
        n_passes=int(candidates.sizes["time"]),
        suppressed_passes=suppressed,
        candidate_fraction_by_pass=[round(float(f), 4) for f in fractions],
    )
    return detections, diagnostics


REGISTRY: dict[str, type] = {
    V0FilterDetector.name: V0FilterDetector,
    V1PhysicsDetector.name: V1PhysicsDetector,
    ReferenceReplayDetector.name: ReferenceReplayDetector,
}

_CONFIGS: dict[type, type[BaseModel]] = {
    V0FilterDetector: V0Config,
    V1PhysicsDetector: V1Config,
    ReferenceReplayDetector: ReferenceReplayConfig,
}


def build_detector(name: str, config: dict | None = None):
    if name not in REGISTRY:
        known = ", ".join(sorted(REGISTRY))
        raise KeyError(f"unknown detector '{name}' (known: {known})")
    detector_type = REGISTRY[name]
    if detector_type in _CONFIGS:
        return detector_type(_CONFIGS[detector_type].model_validate(config or {}))
    if config:
        raise ValueError(f"detector '{name}' does not accept configuration")
    return detector_type()
