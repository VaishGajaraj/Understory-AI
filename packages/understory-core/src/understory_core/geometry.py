"""Per-pair interferometric geometry, computed from orbit ephemeris.

The perpendicular baseline drives geometric decorrelation, so every stacked
pair records B_perp at near/mid/far range — computed from the granule's own
orbit state vectors, never read off a trusted summary field: a summary field
inherits whatever pairing/parsing bug produced it, while ephemeris + a ground
target is checkable arithmetic.

Two gates live here, both defect signals rather than data filters:

- **DEM identity**: the reference and secondary of a pair must have been
  processed against the same DEM. A mismatch means the interferogram mixes
  two topographic models; the pair is disqualified with a logged reason.
- **|B_perp| > 1 km**: NISAR flies a ~350 m orbital tube, so a kilometre-scale
  baseline cannot be a real pairing — only a pairing or parsing bug. Every
  firing is a defect to investigate, not an observation to keep.
"""

from __future__ import annotations

import contextlib
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import cast

import h5py
import numpy as np
from pydantic import BaseModel

logger = logging.getLogger(__name__)

# NISAR's orbital tube is held to a few hundred meters; a perpendicular
# baseline beyond 1 km is physically impossible for a valid pairing on this
# mission and can only be a pairing/parsing defect.
B_PERP_DEFECT_METERS = 1000.0

ORBIT_COMPONENTS = ("position", "velocity", "time")


class GeometryDefectError(ValueError):
    """A geometry value that cannot be data on this mission."""


class PairGeometry(BaseModel):
    """Ephemeris-derived geometry persisted with every stacked pair."""

    granule_id: str
    b_perp_near_m: float
    b_perp_mid_m: float
    b_perp_far_m: float
    temporal_baseline_days: int
    dem_id: str | None
    source: str = "computed-from-orbit-ephemeris"

    model_config = {"frozen": True}

    @property
    def max_abs_b_perp_m(self) -> float:
        return max(abs(self.b_perp_near_m), abs(self.b_perp_mid_m), abs(self.b_perp_far_m))


@dataclass(frozen=True)
class OrbitEphemeris:
    """State vectors for one acquisition: seconds, meters, meters/second."""

    times: np.ndarray  # (n,)
    positions: np.ndarray  # (n, 3) ECEF
    velocities: np.ndarray  # (n, 3) ECEF

    def position_at(self, t: np.ndarray | float) -> np.ndarray:
        """Cubic-Hermite position(s) at time(s) ``t``.

        Linear interpolation of a curved orbit sags by ~a*dt^2/8 (~100 m over
        a 10 s state-vector gap) — far too coarse for meter-scale baselines.
        Hermite interpolation uses the velocities and leaves only jerk-level
        error.
        """
        t_arr = np.atleast_1d(np.asarray(t, dtype=np.float64))
        index = np.clip(
            np.searchsorted(self.times, t_arr, side="right") - 1, 0, len(self.times) - 2
        )
        t0, t1 = self.times[index], self.times[index + 1]
        h = t1 - t0
        s = ((t_arr - t0) / h)[:, None]
        h00 = 2 * s**3 - 3 * s**2 + 1
        h10 = s**3 - 2 * s**2 + s
        h01 = -2 * s**3 + 3 * s**2
        h11 = s**3 - s**2
        p0, p1 = self.positions[index], self.positions[index + 1]
        v0, v1 = self.velocities[index], self.velocities[index + 1]
        positions = h00 * p0 + h10 * h[:, None] * v0 + h01 * p1 + h11 * h[:, None] * v1
        return positions[0] if np.isscalar(t) else positions


def closest_approach(orbit: OrbitEphemeris, target: np.ndarray) -> np.ndarray:
    """Satellite position at closest approach (zero-Doppler) to a ground target.

    Along-track error matters here: at closest approach the velocity is
    perpendicular to the line of sight, so any along-track slop survives the
    perpendicular projection and lands directly in B_perp. A dense grid scan
    is therefore refined by the parabolic vertex of the squared distance and
    evaluated exactly there, leaving negligible along-track error.
    """
    times = np.linspace(orbit.times[0], orbit.times[-1], 4096)
    positions = orbit.position_at(times)
    d2 = ((positions - target[None, :]) ** 2).sum(axis=1)
    i = int(np.argmin(d2))
    if 0 < i < len(times) - 1:
        denominator = d2[i - 1] - 2 * d2[i] + d2[i + 1]
        if denominator > 0:
            shift = 0.5 * (d2[i - 1] - d2[i + 1]) / denominator
            step = times[1] - times[0]
            return orbit.position_at(float(times[i] + shift * step))
    return positions[i]


def perpendicular_baseline(
    reference: OrbitEphemeris, secondary: OrbitEphemeris, target: np.ndarray
) -> float:
    """Signed perpendicular baseline at one ground target, in meters.

    Baseline vector = secondary position - reference position, both at their
    closest approach to the target; the component along the reference line of
    sight is removed, and the sign follows the (line-of-sight x velocity)
    normal so ascending/descending conventions stay consistent.
    """
    ref_pos = closest_approach(reference, target)
    sec_pos = closest_approach(secondary, target)
    los = target - ref_pos
    los = los / np.linalg.norm(los)
    baseline = sec_pos - ref_pos
    perp_vec = baseline - np.dot(baseline, los) * los
    velocity = reference.velocities[len(reference.velocities) // 2]
    normal = np.cross(los, velocity / np.linalg.norm(velocity))
    magnitude = float(np.linalg.norm(perp_vec))
    sign = 1.0 if np.dot(perp_vec, normal) >= 0 else -1.0
    return sign * magnitude


def grid_targets_ecef(x: np.ndarray, y: np.ndarray, crs: str) -> np.ndarray:
    """(3, 3) ECEF ground targets across the swath: grid-left, center, grid-right.

    Taken at the center row; height 0 on the WGS84 ellipsoid — B_perp varies
    by meters across realistic terrain heights, well inside the tolerance of
    the defect gate this feeds.
    """
    from pyproj import Transformer

    row = float(y[len(y) // 2])
    columns = [float(x[0]), float(x[len(x) // 2]), float(x[-1])]
    to_ecef = Transformer.from_crs(crs, "EPSG:4978", always_xy=True)
    targets = [to_ecef.transform(column, row, 0.0) for column in columns]
    return np.asarray(targets, dtype=np.float64)


def read_orbit(h5: h5py.File, role: str) -> OrbitEphemeris | None:
    """Find one acquisition's state vectors by walking the product tree.

    ``role`` is "reference" or "secondary". The product trees are still
    shifting across maturity tiers, so this searches for any group whose path
    names the role and which carries position/velocity/time datasets, rather
    than hardcoding one path.
    """
    found: dict[str, np.ndarray] = {}

    def visit(name: str, obj) -> None:
        if not isinstance(obj, h5py.Group):
            return
        if role.lower() not in name.lower():
            return
        if all(component in obj for component in ORBIT_COMPONENTS) and "position" not in found:
            for component in ORBIT_COMPONENTS:
                dataset = cast("h5py.Dataset", obj[component])
                found[component] = np.asarray(dataset[...], dtype=np.float64)

    h5.visititems(visit)
    if len(found) != len(ORBIT_COMPONENTS):
        return None
    positions = found["position"]
    velocities = found["velocity"]
    times = found["time"]
    if positions.ndim != 2 or positions.shape[1] != 3 or len(times) != len(positions):
        return None
    return OrbitEphemeris(times=times, positions=positions, velocities=velocities)


# Dataset names that say *which* DEM was used. An explicit list, not "any name
# holding 'dem'": real GUNW products also carry "demInterpolation" (the
# resampling method, "biquintic"), and reading that as a second DEM threw out
# every pair as ambiguous.
DEM_SOURCE_NAMES = frozenset({"demsource", "demdescription", "demfiles"})
DEM_NOT_SPECIFIED = "(NOT SPECIFIED)"  # what the ISCE3 writer records when it was not told


def read_dem_ids(h5: h5py.File) -> dict[str, str]:
    """Every DEM identifier the product carries, keyed by tree path.

    Search-based for the same reason as ``read_orbit``: the DEM source sits at
    different paths across product versions. Only datasets named in
    ``DEM_SOURCE_NAMES`` count.
    """
    found: dict[str, str] = {}

    def record(path: str, value) -> None:
        if isinstance(value, bytes):
            value = value.decode(errors="replace")
        if isinstance(value, str) and value.strip() not in ("", DEM_NOT_SPECIFIED):
            found[path] = value.strip()

    def visit(name: str, obj) -> None:
        leaf = name.rsplit("/", 1)[-1].lower()
        if isinstance(obj, h5py.Dataset) and leaf in DEM_SOURCE_NAMES:
            with contextlib.suppress(OSError, TypeError):
                record(name, obj[()])

    h5.visititems(visit)
    return found


def dem_identity(dem_ids: dict[str, str]) -> tuple[str | None, str | None]:
    """(dem_id, mismatch_reason) for one granule's DEM records.

    Where the product records the DEM per acquisition, reference and secondary
    must agree; a mismatch is a disqualifying processing inconsistency. A
    single shared record is taken as the pair's DEM.
    """
    reference = sorted({v for k, v in dem_ids.items() if "reference" in k.lower()})
    secondary = sorted({v for k, v in dem_ids.items() if "secondary" in k.lower()})
    if reference and secondary and reference != secondary:
        return None, f"dem-mismatch: reference {reference} != secondary {secondary}"
    shared = sorted(set(dem_ids.values()))
    if not shared:
        return None, None
    if len(shared) > 1 and not (reference or secondary):
        return None, f"dem-ambiguous: product names {len(shared)} DEMs {shared}"
    return (reference or shared)[0], None


def check_perpendicular_baseline(geometry: PairGeometry) -> None:
    """The |B_perp| > 1 km ingest gate. Raises GeometryDefect — never filters.

    On this mission's orbital tube such a baseline can only be a pairing or
    parsing bug, so the error text says "defect", and callers log it as one.
    """
    if geometry.max_abs_b_perp_m > B_PERP_DEFECT_METERS:
        raise GeometryDefectError(
            f"{geometry.granule_id}: |B_perp| {geometry.max_abs_b_perp_m:.0f} m exceeds "
            f"{B_PERP_DEFECT_METERS:.0f} m — impossible on NISAR's orbital tube; "
            "this is a pairing/parsing defect, not data"
        )


def pair_geometry_from_granule(
    path: Path | str,
    *,
    granule_id: str,
    temporal_baseline_days: int,
    grid_x: np.ndarray,
    grid_y: np.ndarray,
    crs: str,
) -> tuple[PairGeometry | None, str | None]:
    """(geometry, disqualification_reason) for one granule on disk.

    Returns ``(None, None)`` when the product carries no readable ephemeris —
    absence of metadata is recorded, not punished. Returns ``(None, reason)``
    when the granule is disqualified (DEM mismatch, baseline defect).
    """
    with h5py.File(path, "r") as h5:
        reference = read_orbit(h5, "reference")
        secondary = read_orbit(h5, "secondary")
        dem_id, dem_reason = dem_identity(read_dem_ids(h5))
    if dem_reason is not None:
        return None, dem_reason
    if reference is None or secondary is None:
        return None, None

    targets = grid_targets_ecef(grid_x, grid_y, crs)
    baselines = [perpendicular_baseline(reference, secondary, target) for target in targets]
    ranges = [
        float(np.linalg.norm(closest_approach(reference, target) - target)) for target in targets
    ]
    ordered = [baseline for _, baseline in sorted(zip(ranges, baselines, strict=True))]
    geometry = PairGeometry(
        granule_id=granule_id,
        b_perp_near_m=round(ordered[0], 2),
        b_perp_mid_m=round(ordered[1], 2),
        b_perp_far_m=round(ordered[2], 2),
        temporal_baseline_days=temporal_baseline_days,
        dem_id=dem_id,
    )
    try:
        check_perpendicular_baseline(geometry)
    except GeometryDefectError as defect:
        return None, str(defect)
    return geometry, None
