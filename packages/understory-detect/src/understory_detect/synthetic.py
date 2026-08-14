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
from pydantic import BaseModel, Field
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

    model_config = {"frozen": True}

    def times(self) -> pd.DatetimeIndex:
        return pd.date_range(str(self.start), periods=self.n_steps, freq="12D")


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
    no_instrument = (
        "synthetic scene: coherence is drawn from a Gaussian noise model "
        f"(pixel sigma {config.pixel_sigma}, temporal sigma {config.temporal_sigma}), "
        "not estimated from multilook speckle"
    )
    return {
        "stack_schema_version": STACK_SCHEMA_VERSION,
        "looks_nominal": None,
        "looks_nominal_reason": no_instrument,
        "looks_effective": None,
        "looks_effective_reason": no_instrument,
        "pair_geometry": json.dumps(
            [
                {"granule_id": f"synthetic-{i:03d}", "source": "no-ephemeris"}
                for i in range(config.n_steps)
            ]
        ),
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
        onset = config.start + timedelta(days=12 * disturbance.from_step)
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
