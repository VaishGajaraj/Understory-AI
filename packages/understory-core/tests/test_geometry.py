"""Per-pair geometry from ephemeris, and the two disqualification paths.

The orbit fixtures are deliberately analytic: a straight track at constant
altitude with a pure cross-track offset, for which the perpendicular baseline
is exactly the offset. That makes the assertions checkable arithmetic rather
than a regression lock on whatever the code happened to produce.
"""

from __future__ import annotations

import h5py
import numpy as np
import pytest
from understory_core.geometry import (
    B_PERP_DEFECT_METERS,
    GeometryDefectError,
    OrbitEphemeris,
    PairGeometry,
    check_perpendicular_baseline,
    dem_identity,
    pair_geometry_from_granule,
    perpendicular_baseline,
    read_dem_ids,
    read_orbit,
)

EARTH_RADIUS_M = 6_378_137.0
ALTITUDE_M = 747_000.0
ORBIT_GROUP = "science/LSAR/GUNW/metadata/orbit"
GRID_GROUP = "science/LSAR/GUNW/grids/frequencyA/wrappedInterferogram"


def straight_orbit(cross_track_offset_m: float = 0.0) -> OrbitEphemeris:
    """A track over the (lon=0, lat=0) target, offset perpendicular to its look.

    The satellite flies along +y (ECEF) at x = R + h, so the target at
    (R, 0, 0) is viewed along -x. An offset in z is therefore purely
    cross-track, and the perpendicular baseline between two such orbits is
    exactly the difference in z.
    """
    times = np.linspace(-30.0, 30.0, 13)
    speed = 7500.0
    positions = np.stack(
        [
            np.full_like(times, EARTH_RADIUS_M + ALTITUDE_M),
            times * speed,
            np.full_like(times, cross_track_offset_m),
        ],
        axis=1,
    )
    velocities = np.stack(
        [np.zeros_like(times), np.full_like(times, speed), np.zeros_like(times)], axis=1
    )
    return OrbitEphemeris(times=times, positions=positions, velocities=velocities)


TARGET = np.array([EARTH_RADIUS_M, 0.0, 0.0])


def write_granule(
    path,
    *,
    b_perp_m: float = 120.0,
    dem_reference: str | None = "COP30_v1",
    dem_secondary: str | None = "COP30_v1",
    with_orbits: bool = True,
) -> None:
    """A GUNW-shaped fixture carrying orbits, a DEM record, and a 20 m layer."""
    with h5py.File(path, "w") as h5:
        grid = h5.require_group(GRID_GROUP)
        grid.create_dataset("HH/coherenceMagnitude", data=np.full((6, 6), 0.5, dtype=np.float32))
        # A small grid straddling lon/lat 0 so ECEF targets sit near TARGET.
        grid.create_dataset("xCoordinates", data=np.linspace(-0.01, 0.01, 6))
        grid.create_dataset("yCoordinates", data=np.linspace(0.01, -0.01, 6))
        projection = grid.create_dataset("projection", data=4326)
        projection.attrs["epsg_code"] = 4326
        grid.create_dataset("numberOfAzimuthLooks", data=4)
        grid.create_dataset("numberOfRangeLooks", data=3)

        if with_orbits:
            for role, offset in (("reference", 0.0), ("secondary", b_perp_m)):
                orbit = straight_orbit(offset)
                group = h5.require_group(f"{ORBIT_GROUP}/{role}")
                group.create_dataset("time", data=orbit.times)
                group.create_dataset("position", data=orbit.positions)
                group.create_dataset("velocity", data=orbit.velocities)
        for role, dem in (("reference", dem_reference), ("secondary", dem_secondary)):
            if dem is not None:
                h5.require_group(f"metadata/processing/{role}").create_dataset(
                    "demSource", data=np.bytes_(dem)
                )


def test_perpendicular_baseline_recovers_a_known_cross_track_offset():
    reference, secondary = straight_orbit(0.0), straight_orbit(250.0)
    assert abs(perpendicular_baseline(reference, secondary, TARGET)) == pytest.approx(
        250.0, abs=1.0
    )


def test_perpendicular_baseline_is_zero_for_a_repeated_track():
    reference = straight_orbit(0.0)
    assert perpendicular_baseline(reference, straight_orbit(0.0), TARGET) == pytest.approx(
        0.0, abs=1.0
    )


def test_baseline_is_signed_so_geometry_conventions_survive():
    positive = perpendicular_baseline(straight_orbit(0.0), straight_orbit(300.0), TARGET)
    negative = perpendicular_baseline(straight_orbit(0.0), straight_orbit(-300.0), TARGET)
    assert positive == pytest.approx(-negative, abs=1.0)
    assert positive * negative < 0


def test_geometry_is_computed_at_near_mid_and_far(tmp_path):
    path = tmp_path / "granule.h5"
    write_granule(path, b_perp_m=180.0)
    geometry, reason = pair_geometry_from_granule(
        path,
        granule_id="G-1",
        temporal_baseline_days=12,
        grid_x=np.linspace(-0.01, 0.01, 6),
        grid_y=np.linspace(0.01, -0.01, 6),
        crs="EPSG:4326",
    )
    assert reason is None
    assert geometry is not None
    assert geometry.source == "computed-from-orbit-ephemeris"
    for value in (geometry.b_perp_near_m, geometry.b_perp_mid_m, geometry.b_perp_far_m):
        assert abs(value) == pytest.approx(180.0, abs=5.0)
    assert geometry.temporal_baseline_days == 12
    assert geometry.dem_id == "COP30_v1"


def test_missing_ephemeris_is_recorded_not_punished(tmp_path):
    """Absence of metadata is not evidence of a defect."""
    path = tmp_path / "granule.h5"
    write_granule(path, with_orbits=False)
    geometry, reason = pair_geometry_from_granule(
        path,
        granule_id="G-1",
        temporal_baseline_days=12,
        grid_x=np.linspace(-0.01, 0.01, 6),
        grid_y=np.linspace(0.01, -0.01, 6),
        crs="EPSG:4326",
    )
    assert geometry is None
    assert reason is None


def test_dem_mismatch_disqualifies_the_pair_with_a_reason(tmp_path):
    path = tmp_path / "granule.h5"
    write_granule(path, dem_reference="COP30_v1", dem_secondary="COP30_v2")
    geometry, reason = pair_geometry_from_granule(
        path,
        granule_id="G-1",
        temporal_baseline_days=12,
        grid_x=np.linspace(-0.01, 0.01, 6),
        grid_y=np.linspace(0.01, -0.01, 6),
        crs="EPSG:4326",
    )
    assert geometry is None
    assert reason is not None
    assert "dem-mismatch" in reason
    assert "COP30_v2" in reason


def test_identical_dem_across_the_pair_is_asserted_not_assumed(tmp_path):
    path = tmp_path / "granule.h5"
    write_granule(path, dem_reference="COP30_v1", dem_secondary="COP30_v1")
    with h5py.File(path, "r") as h5:
        dem_id, reason = dem_identity(read_dem_ids(h5))
    assert dem_id == "COP30_v1"
    assert reason is None


def test_baseline_over_a_kilometre_is_a_defect_not_data(tmp_path):
    path = tmp_path / "granule.h5"
    write_granule(path, b_perp_m=1500.0)
    geometry, reason = pair_geometry_from_granule(
        path,
        granule_id="G-BAD",
        temporal_baseline_days=12,
        grid_x=np.linspace(-0.01, 0.01, 6),
        grid_y=np.linspace(0.01, -0.01, 6),
        crs="EPSG:4326",
    )
    assert geometry is None
    assert reason is not None
    assert "defect" in reason
    assert "G-BAD" in reason


def test_gate_fires_exactly_at_the_threshold():
    def geometry(value: float) -> PairGeometry:
        return PairGeometry(
            granule_id="G",
            b_perp_near_m=value,
            b_perp_mid_m=value,
            b_perp_far_m=value,
            temporal_baseline_days=12,
            dem_id=None,
        )

    check_perpendicular_baseline(geometry(B_PERP_DEFECT_METERS))  # boundary is data
    with pytest.raises(GeometryDefectError, match="orbital tube"):
        check_perpendicular_baseline(geometry(B_PERP_DEFECT_METERS + 1))
    # The gate is on magnitude, so a large negative baseline fires too.
    with pytest.raises(GeometryDefectError):
        check_perpendicular_baseline(geometry(-(B_PERP_DEFECT_METERS + 1)))


def test_gate_uses_the_worst_corner_not_the_midpoint():
    """A pair can be inside the tube at mid-range and outside it at far range."""
    geometry = PairGeometry(
        granule_id="G",
        b_perp_near_m=100.0,
        b_perp_mid_m=200.0,
        b_perp_far_m=1800.0,
        temporal_baseline_days=12,
        dem_id=None,
    )
    with pytest.raises(GeometryDefectError):
        check_perpendicular_baseline(geometry)


def test_read_orbit_returns_none_when_the_tree_lacks_state_vectors(tmp_path):
    path = tmp_path / "granule.h5"
    write_granule(path, with_orbits=False)
    with h5py.File(path, "r") as h5:
        assert read_orbit(h5, "reference") is None


def test_a_product_laid_out_as_isce3_writes_it_is_kept_with_its_looks(tmp_path):
    """The DEM and look records sit where the ISCE3 GUNW writer puts them.

    ``demInterpolation`` names a resampling method. Read as a second DEM, it
    disqualified every real pair.
    """
    from understory_core.ingest import read_layer_grid

    path = tmp_path / "isce3.h5"
    write_granule(path, dem_reference=None, dem_secondary=None)
    info = "science/LSAR/GUNW/metadata/processingInformation"
    with h5py.File(path, "r+") as h5:
        h5.create_dataset(f"{info}/inputs/demSource", data=np.bytes_("COP30_v1"))
        h5.create_dataset(
            f"{info}/algorithms/geocoding/demInterpolation", data=np.bytes_("biquintic")
        )
        for group, azimuth, slant in (
            ("wrappedInterferogram", 6, 3),
            ("unwrappedInterferogram", 24, 12),
        ):
            looks = h5.require_group(f"{info}/parameters/{group}/frequencyA")
            looks.create_dataset("numberOfAzimuthLooks", data=azimuth)
            looks.create_dataset("numberOfRangeLooks", data=slant)
    x, y, crs, looks = read_layer_grid(path)
    geometry, reason = pair_geometry_from_granule(
        path, granule_id="g", temporal_baseline_days=12, grid_x=x, grid_y=y, crs=crs
    )
    assert reason is None
    assert geometry is not None and geometry.dem_id == "COP30_v1"
    assert looks == {"azimuth": 6, "range": 3}, "the 20 m layer's looks, not the 80 m layer's"
