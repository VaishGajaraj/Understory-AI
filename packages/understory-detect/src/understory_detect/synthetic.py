"""Synthetic coherence scene generator.

Plants disturbances of known shape, size, date, and depth into realistic
per-pixel noise, and emits the matching ground-truth labels. Three jobs:

1. CI fixture — the toy benchmark runs the full pipeline on a generated scene.
2. Detector development loop — iterate before real granules flow.
3. Minimum-detectable-size probing — sweep planted sizes against the detector
   (scripts/size_sweep.py) to chart where detection fails.

Standing caveat, inherited deliberately: synthetic results are scaffolding,
never claims. Published numbers come from real granules and external ground
truth only.
"""

from __future__ import annotations

import json
from datetime import date, timedelta
from typing import Literal

import numpy as np
import pandas as pd
import xarray as xr
from pydantic import BaseModel, Field, model_validator
from understory_core.decorrelation import DEFAULT_CLASS, pair_decorrelation_factor
from understory_core.geometry import B_PERP_DEFECT_METERS
from understory_core.stack import STACK_SCHEMA_VERSION

# Shared with the detector's own event extraction: identical lon/lat pixel-area
# math, kept in one place. events.py is the natural home — it is the pipeline
# path, synthetic is the fixture generator that mirrors it.
from understory_labels import SCHEMA_VERSION

from understory_detect.events import _pixel_area_ha


class PlantedDisturbance(BaseModel):
    """One disturbance injected into a synthetic scene."""

    id: str
    shape: Literal["line", "blob"]
    # Center in scene fractional coordinates (0..1 across the grid).
    center: tuple[float, float] = (0.5, 0.5)
    # line: length in pixels along a diagonal, width_px wide.
    # blob: side of a square patch in pixels.
    size_px: int = 20
    width_px: int = 2  # line width; ignored for blobs
    coherence: float = 0.2  # coherence inside the disturbance
    # Sub-pixel fill: fraction of each covered cell the disturbance occupies.
    # A 5 m skid trail in a 55 m pixel fills ~0.1 of it; the rest stays
    # coherent forest, diluting the measured drop. 1.0 = fills the cell.
    fill_fraction: float = 1.0
    from_step: int = 5  # first timestep the disturbance is present
    persistent: bool = True  # False = present at from_step only (weather-like)

    model_config = {"frozen": True}

    def effective_coherence(self, base: float) -> float:
        """Cell-level coherence after sub-pixel dilution against a base level."""
        return self.fill_fraction * self.coherence + (1 - self.fill_fraction) * base


class SceneConfig(BaseModel):
    """A synthetic scene: grid, cadence, noise, and planted disturbances."""

    n_pixels: int = 100
    n_steps: int = 8
    start: date = date(2025, 12, 13)
    lon_min: float = -55.025
    lon_max: float = -54.975
    lat_min: float = -7.025
    lat_max: float = -6.975
    base_coherence: float = 0.70
    pixel_sigma: float = 0.03  # static per-pixel variation
    temporal_sigma: float = 0.05  # per-observation noise
    seed: int = 1734
    disturbances: list[PlantedDisturbance] = Field(default_factory=list)

    # --- Radar realism (all optional; unset = the legacy Gaussian scene) ---
    # Estimate each coherence from simulated L-look complex samples instead of
    # adding Gaussian noise, so the scene carries the real estimator's bias
    # toward higher values at low coherence and its (1-g^2)/sqrt(2L) spread.
    # With looks set, temporal_sigma is environmental variability of the
    # *true* coherence, applied before estimation.
    looks: int | None = Field(default=None, ge=2)
    # Per-pair perpendicular baseline (m) and temporal baseline (days). When
    # either is set, true coherence is scaled pair by pair through the same
    # decorrelation model the physics-normalized detector divides out,
    # relative to a zero-baseline 12-day pair, so base_coherence keeps its
    # meaning ("coherence of a nominal pair") and the scene records the
    # geometry in schema-2 provenance like a real stack.
    b_perp_m: list[float] | None = None
    temporal_baseline_days: list[int] | None = None
    land_cover_class: str = DEFAULT_CLASS
    # True temporal decorrelation constant of the scene; unset = the class
    # prior. Setting it lets a test plant a world the priors get wrong.
    tau_days: float | None = Field(default=None, gt=0)

    model_config = {"frozen": True}

    @model_validator(mode="after")
    def _per_pair_lengths(self) -> SceneConfig:
        for name in ("b_perp_m", "temporal_baseline_days"):
            values = getattr(self, name)
            if values is not None and len(values) != self.n_steps:
                raise ValueError(f"{name} has {len(values)} entries for {self.n_steps} pairs")
        return self

    @property
    def has_geometry(self) -> bool:
        return self.b_perp_m is not None or self.temporal_baseline_days is not None

    def pair_b_perp(self) -> list[float]:
        return list(self.b_perp_m) if self.b_perp_m is not None else [0.0] * self.n_steps

    def pair_days(self) -> list[int]:
        if self.temporal_baseline_days is not None:
            return list(self.temporal_baseline_days)
        return [12] * self.n_steps

    def times(self) -> pd.DatetimeIndex:
        """Reference-acquisition date of each pair.

        Consecutive pairs chain: a pair spanning 24 days (a missed acquisition)
        pushes every later pair back by 12 days, as it would on orbit.
        """
        if self.temporal_baseline_days is None:
            return pd.date_range(str(self.start), periods=self.n_steps, freq="12D")
        offsets = np.concatenate([[0], np.cumsum(self.temporal_baseline_days[:-1])])
        return pd.DatetimeIndex(
            [pd.Timestamp(self.start) + pd.Timedelta(days=int(d)) for d in offsets]
        )

    def pair_dates(self) -> list[date]:
        """``times()`` as plain dates, for label windows."""
        start = self.start
        if self.temporal_baseline_days is None:
            return [start + timedelta(days=12 * i) for i in range(self.n_steps)]
        offsets = np.concatenate([[0], np.cumsum(self.temporal_baseline_days[:-1])])
        return [start + timedelta(days=int(d)) for d in offsets]

    def pair_factors(self) -> np.ndarray:
        """Per-pair coherence scaling relative to a zero-baseline 12-day pair."""
        nominal = pair_decorrelation_factor(
            b_perp_m=0.0,
            temporal_baseline_days=12,
            land_cover_class=self.land_cover_class,
            tau_days=self.tau_days,
        )
        return np.array(
            [
                pair_decorrelation_factor(
                    b_perp_m=b,
                    temporal_baseline_days=d,
                    land_cover_class=self.land_cover_class,
                    tau_days=self.tau_days,
                )
                / nominal
                for b, d in zip(self.pair_b_perp(), self.pair_days(), strict=True)
            ]
        )


def estimate_coherence(gamma_true: np.ndarray, looks: int, rng: np.random.Generator) -> np.ndarray:
    """Sample-coherence magnitude from ``looks`` simulated complex looks.

    For each cell draw two circular complex Gaussian signals with correlation
    gamma_true and form |sum s1 s2*| / sqrt(sum|s1|^2 sum|s2|^2) — the same
    estimator an interferometric processor applies. The result carries the
    estimator's known behaviour for free: positive bias at low coherence
    (a fully decorrelated cell reads ~0.886/sqrt(L), not 0) and spread that
    shrinks toward gamma = 1.
    """
    gamma = np.clip(np.asarray(gamma_true, dtype=float), 0.0, 1.0)
    shape = (*gamma.shape, looks)

    def circular() -> np.ndarray:
        return (rng.standard_normal(shape) + 1j * rng.standard_normal(shape)) / np.sqrt(2.0)

    s1 = circular()
    g = gamma[..., None]
    s2 = g * s1 + np.sqrt(1.0 - g**2) * circular()
    cross = np.abs((s1 * np.conj(s2)).sum(axis=-1))
    power = np.sqrt((np.abs(s1) ** 2).sum(axis=-1) * (np.abs(s2) ** 2).sum(axis=-1))
    return cross / power


def generate_scene(config: SceneConfig) -> xr.Dataset:
    """Generate the coherence stack for a scene config. Deterministic per seed."""
    rng = np.random.default_rng(config.seed)
    n = config.n_pixels
    lons = np.linspace(config.lon_min, config.lon_max, n)
    lats = np.linspace(config.lat_max, config.lat_min, n)  # north-up raster order

    base = config.base_coherence + rng.normal(0, config.pixel_sigma, size=(n, n))
    coherence = base[None, :, :] + rng.normal(0, config.temporal_sigma, size=(config.n_steps, n, n))

    for disturbance in config.disturbances:
        ys, xs = _footprint(disturbance, n)
        last_step = config.n_steps if disturbance.persistent else disturbance.from_step + 1
        level = disturbance.effective_coherence(config.base_coherence)
        for t in range(disturbance.from_step, last_step):
            coherence[t, ys, xs] = level + rng.normal(0, 0.03, size=len(ys))

    if config.has_geometry:
        coherence = coherence * config.pair_factors()[:, None, None]
    if config.looks is not None:
        truth = np.clip(coherence, 0.0, 1.0)
        coherence = np.stack([estimate_coherence(step, config.looks, rng) for step in truth])

    return xr.Dataset(
        {"coherence": (("time", "y", "x"), np.clip(coherence, 0.0, 1.0).astype(np.float32))},
        coords={"time": config.times(), "y": lats, "x": lons},
        attrs={
            "title": "Understory synthetic coherence scene",
            "crs": "EPSG:4326",
            "generator": "understory_detect.synthetic",
            "seed": config.seed,
            **_synthetic_provenance(config),
        },
    )


def _synthetic_provenance(config: SceneConfig) -> dict:
    """Schema-2 provenance for a generated scene: present, and honestly empty.

    A synthetic product has to answer the same questions a real one does, and
    for a generated scene every answer is "there is no instrument here". Saying
    so explicitly is what stops a synthetic stack from being read as if its
    coherence carried a real error model — the fields are null *with reasons*,
    never absent and never filled with plausible-looking numbers.
    """
    if config.looks is None:
        no_instrument = (
            "synthetic scene: coherence is drawn from a Gaussian noise model "
            f"(pixel sigma {config.pixel_sigma}, temporal sigma {config.temporal_sigma}), "
            "not estimated from multilook speckle"
        )
        looks: dict = {
            "looks_nominal": None,
            "looks_nominal_reason": no_instrument,
            "looks_effective": None,
            "looks_effective_reason": no_instrument,
        }
    else:
        # The simulation draws independent looks, so nominal and effective are
        # the same number by construction — and the method says so.
        looks = {
            "looks_nominal": config.looks,
            "looks_effective": float(config.looks),
            "looks_effective_method": "synthetic: independent simulated looks, known exactly",
        }
    if config.has_geometry:
        geometry = [
            {
                "granule_id": f"synthetic-{i:03d}",
                "b_perp_near_m": b,
                "b_perp_mid_m": b,
                "b_perp_far_m": b,
                "temporal_baseline_days": d,
                "dem_id": None,
                "source": "synthetic-geometry",
            }
            for i, (b, d) in enumerate(zip(config.pair_b_perp(), config.pair_days(), strict=True))
        ]
    else:
        geometry = [
            {"granule_id": f"synthetic-{i:03d}", "source": "no-ephemeris"}
            for i in range(config.n_steps)
        ]
    return {
        "stack_schema_version": STACK_SCHEMA_VERSION,
        **looks,
        "pair_geometry": json.dumps(geometry),
        "disqualified_pairs": json.dumps([]),
        "dem_ids": [],
        "b_perp_gate_m": B_PERP_DEFECT_METERS,
    }


def truth_features(config: SceneConfig) -> list[dict]:
    """GeoJSON Features (label-schema properties) for each planted disturbance.

    Persistent disturbances become confirmed events; transient ones become
    rejected events (verified natural decorrelation) — mirroring how a field
    partner would label them.
    """
    n = config.n_pixels
    lons = np.linspace(config.lon_min, config.lon_max, n)
    lats = np.linspace(config.lat_max, config.lat_min, n)
    features = []
    for disturbance in config.disturbances:
        ys, xs = _footprint(disturbance, n)
        lon_lo, lon_hi = float(lons[xs.min()]), float(lons[xs.max()])
        lat_lo, lat_hi = float(lats[ys.max()]), float(lats[ys.min()])
        onset = config.pair_dates()[disturbance.from_step]
        area_ha = len(ys) * _pixel_area_ha(lons, lats, "EPSG:4326")
        features.append(
            {
                "type": "Feature",
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [
                        [
                            [lon_lo, lat_hi],
                            [lon_hi, lat_hi],
                            [lon_hi, lat_lo],
                            [lon_lo, lat_lo],
                            [lon_lo, lat_hi],
                        ]
                    ],
                },
                "properties": {
                    "id": disturbance.id,
                    "schema_version": SCHEMA_VERSION,
                    "date_window": {
                        "start": str(onset - timedelta(days=12)),
                        "end": str(onset),
                    },
                    "event_class": ("access-road" if disturbance.shape == "line" else "other"),
                    "status": "confirmed" if disturbance.persistent else "rejected",
                    "biome": "synthetic",
                    "evidence_source": "synthetic fixture — generated, not observed",
                    "area_ha": round(area_ha, 2),
                },
            }
        )
    return features


def _footprint(disturbance: PlantedDisturbance, n: int) -> tuple[np.ndarray, np.ndarray]:
    """Pixel indices (ys, xs) covered by a disturbance, deduplicated.

    Clipping at the grid edge folds out-of-range indices onto the boundary,
    which would otherwise list the same cell twice — harmless when painting,
    but truth_features derives label areas from the index count, and a
    double-counted edge cell inflates area_ha."""
    cy = int(disturbance.center[1] * (n - 1))
    cx = int(disturbance.center[0] * (n - 1))
    half = disturbance.size_px // 2
    if disturbance.shape == "line":
        # width_px-wide diagonal centered on (cy, cx), widened row-wise
        width = max(1, disturbance.width_px)
        steps = np.arange(-half, disturbance.size_px - half)
        ys = np.clip(cy + steps, 0, n - width)
        xs = np.clip(cx + steps, 0, n - 1)
        return _unique(
            np.concatenate([ys + dy for dy in range(width)]),
            np.concatenate([xs for _ in range(width)]),
        )
    # blob: square patch
    side = np.arange(-half, disturbance.size_px - half)
    yy, xx = np.meshgrid(np.clip(cy + side, 0, n - 1), np.clip(cx + side, 0, n - 1))
    return _unique(yy.ravel(), xx.ravel())


def _unique(ys: np.ndarray, xs: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    flat = np.unique(np.stack([ys, xs], axis=1), axis=0)
    return flat[:, 0], flat[:, 1]


# The toy benchmark's scene: one persistent ~2 km road, one transient rain blob.
TOY_SCENE = SceneConfig(
    disturbances=[
        PlantedDisturbance(
            id="toy-road-001", shape="line", center=(0.5, 0.5), size_px=40, from_step=5
        ),
        PlantedDisturbance(
            id="toy-rain-001",
            shape="blob",
            center=(0.15, 0.75),
            size_px=10,
            coherence=0.35,
            from_step=5,
            persistent=False,
        ),
    ]
)


# --- Geometry-stress benchmark (benchmarks/synthetic-geometry) --------------
# Sixteen 12-day pairs with realistic radar statistics (50 simulated looks).
# Two stresses that move coherence scene-wide without anything happening on
# the ground: one missed acquisition (pair 8 spans 24 days) and a two-pass
# perpendicular-baseline excursion (pairs 12-13 at ~1.4-1.5 km). Real events
# begin *on* the stressed passes; a transient rain blob must be ignored.
_STRESS_DAYS = [12] * 16
_STRESS_DAYS[8] = 24
_STRESS_B_PERP = [40.0] * 16
_STRESS_B_PERP[12] = 1500.0
_STRESS_B_PERP[13] = 1400.0

_STRESS_EVENTS = [
    PlantedDisturbance(
        id="gap-road",
        shape="line",
        center=(0.35, 0.4),
        size_px=40,
        width_px=3,
        coherence=0.18,
        from_step=8,
    ),
    PlantedDisturbance(
        id="gap-clearing", shape="blob", center=(0.75, 0.25), size_px=8, coherence=0.2, from_step=8
    ),
    PlantedDisturbance(
        id="baseline-clearing",
        shape="blob",
        center=(0.7, 0.75),
        size_px=8,
        coherence=0.2,
        from_step=12,
    ),
    PlantedDisturbance(
        id="rain",
        shape="blob",
        center=(0.15, 0.8),
        size_px=10,
        coherence=0.3,
        from_step=10,
        persistent=False,
    ),
]

GEOMETRY_STRESS_SCENE = SceneConfig(
    n_steps=16,
    looks=50,
    base_coherence=0.62,
    temporal_sigma=0.02,
    b_perp_m=_STRESS_B_PERP,
    temporal_baseline_days=_STRESS_DAYS,
    disturbances=_STRESS_EVENTS,
)

# The control: the same scene and events on a clean orbit (every pair 12 days,
# a constant 40 m baseline). A physics-normalized detector that only wins when
# geometry misbehaves must at least not lose here.
GEOMETRY_CONTROL_SCENE = GEOMETRY_STRESS_SCENE.model_copy(
    update={"b_perp_m": [40.0] * 16, "temporal_baseline_days": [12] * 16}
)


# --- Coherence-gain scene ----------------------------------------------------
#
# Set from real measurements, not from the priors: results/public-coherence
# finds closed forest at C-band near the estimator floor at 12 days in the
# growing season (mean 0.04-0.08), and forest cleared during 2020 at a 12-day
# mean of 0.14-0.27 by September-November. The scene plants that: forest whose
# true coherence is 0.06, estimated from 324 looks (the floor of the global
# coherence data set), and clearings whose true coherence rises to 0.25.
# A one-pass dry spell raises coherence over a patch and then goes away. The
# numbers come from real data; the scene itself is synthetic.
_GAIN_EVENTS = [
    PlantedDisturbance(
        id="clearing-a", shape="blob", center=(0.25, 0.3), size_px=10, coherence=0.25, from_step=7
    ),
    PlantedDisturbance(
        id="clearing-b", shape="blob", center=(0.7, 0.25), size_px=8, coherence=0.25, from_step=9
    ),
    PlantedDisturbance(
        id="clearing-c", shape="blob", center=(0.7, 0.75), size_px=12, coherence=0.2, from_step=11
    ),
    PlantedDisturbance(
        id="dry-spell",
        shape="blob",
        center=(0.2, 0.8),
        size_px=12,
        coherence=0.3,
        from_step=10,
        persistent=False,
    ),
]

CLEARING_GAIN_SCENE = SceneConfig(
    n_steps=16,
    looks=324,
    base_coherence=0.06,
    pixel_sigma=0.01,
    temporal_sigma=0.01,
    b_perp_m=[40.0] * 16,
    temporal_baseline_days=[12] * 16,
    disturbances=_GAIN_EVENTS,
)
