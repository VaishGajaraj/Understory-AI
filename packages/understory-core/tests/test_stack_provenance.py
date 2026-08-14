"""Schema-2 provenance on a built stack, including the disqualification paths.

These are the end-to-end assertions behind docs/PROVENANCE.md: a stack that
cannot say how many looks it has, what baseline it was flown on, or which DEM
it was processed against cannot be interpreted, so the fields have to survive
construction and the round trip through Zarr.
"""

from __future__ import annotations

import json
from datetime import datetime

import numpy as np
import pytest
import xarray as xr
from test_geometry import straight_orbit
from understory_core.aoi import AreaOfInterest
from understory_core.discovery import GunwPair
from understory_core.manifest import GranuleRecord, IngestManifest, utcnow
from understory_core.radiometry import simulate_zero_coherence_magnitudes
from understory_core.stack import STACK_SCHEMA_VERSION, CoherenceStack

GRID_GROUP = "science/LSAR/GUNW/grids/frequencyA/wrappedInterferogram"
ORBIT_GROUP = "science/LSAR/GUNW/metadata/orbit"


@pytest.fixture
def aoi() -> AreaOfInterest:
    return AreaOfInterest(
        name="provenance-test",
        geometry={
            "type": "Polygon",
            "coordinates": [
                [
                    [-0.02, -0.02],
                    [0.02, -0.02],
                    [0.02, 0.02],
                    [-0.02, 0.02],
                    [-0.02, -0.02],
                ]
            ],
        },
    )


def write_granule(
    path,
    *,
    coherence: np.ndarray,
    b_perp_m: float = 150.0,
    dem_reference: str = "COP30_v1",
    dem_secondary: str = "COP30_v1",
    azimuth_looks: int | None = 4,
    range_looks: int | None = 3,
) -> None:
    import h5py

    rows, cols = coherence.shape
    with h5py.File(path, "w") as h5:
        grid = h5.require_group(GRID_GROUP)
        grid.create_dataset("HH/coherenceMagnitude", data=coherence.astype(np.float32))
        grid.create_dataset("xCoordinates", data=np.linspace(-0.03, 0.03, cols))
        grid.create_dataset("yCoordinates", data=np.linspace(0.03, -0.03, rows))
        projection = grid.create_dataset("projection", data=4326)
        projection.attrs["epsg_code"] = 4326
        if azimuth_looks is not None:
            grid.create_dataset("numberOfAzimuthLooks", data=azimuth_looks)
        if range_looks is not None:
            grid.create_dataset("numberOfRangeLooks", data=range_looks)
        for role, offset in (("reference", 0.0), ("secondary", b_perp_m)):
            orbit = straight_orbit(offset)
            group = h5.require_group(f"{ORBIT_GROUP}/{role}")
            group.create_dataset("time", data=orbit.times)
            group.create_dataset("position", data=orbit.positions)
            group.create_dataset("velocity", data=orbit.velocities)
        for role, dem in (("reference", dem_reference), ("secondary", dem_secondary)):
            h5.require_group(f"metadata/processing/{role}").create_dataset(
                "demSource", data=np.bytes_(dem)
            )


def seed_series(tmp_path, aoi, *, granule_specs, rows=24, cols=24):
    """Write granules into a cache with manifest rows, and return the pairs.

    Manifest rows are what make the granules visible to screening: the screen
    reads only granules the ingest record already vouches for, so it can never
    turn a metadata question into a download.
    """
    cache = tmp_path / "granules"
    cache.mkdir()
    manifest = IngestManifest.for_cache(cache)
    pairs = []
    windows = [
        ("2026-01-01T00:00:00", "2026-01-13T00:00:00"),
        ("2026-01-13T00:00:00", "2026-01-25T00:00:00"),
        ("2026-01-25T00:00:00", "2026-02-06T00:00:00"),
    ]
    for index, spec in enumerate(granule_specs):
        granule_id = f"pair-{index}"
        path = cache / f"{granule_id}.h5"
        write_granule(
            path,
            coherence=np.full((rows, cols), 0.6, dtype=np.float32),
            **spec,
        )
        reference, secondary = windows[index]
        pair = GunwPair(
            granule_id=granule_id,
            track=99,
            frame=75,
            flight_direction="DESCENDING",
            reference_start=datetime.fromisoformat(reference),
            secondary_start=datetime.fromisoformat(secondary),
            url=f"https://example.invalid/{granule_id}.h5",
            s3_url=None,
            calibration_tier="provisional",
        )
        pairs.append(pair)
        manifest.record(
            GranuleRecord(
                granule_id=granule_id,
                calibration_tier=pair.calibration_tier,
                track=pair.track,
                frame=pair.frame,
                reference_start=pair.reference_start,
                secondary_start=pair.secondary_start,
                path=path,
                size_bytes=path.stat().st_size,
                completed_at=utcnow(),
            )
        )
    return cache, pairs


def test_stack_carries_schema_2_geometry_and_looks(tmp_path, aoi):
    cache, pairs = seed_series(
        tmp_path, aoi, granule_specs=[{"b_perp_m": b} for b in (120.0, 200.0, 90.0)]
    )
    stack = CoherenceStack.build(aoi, pairs, tmp_path / "stack.zarr", cache_dir=cache)
    attrs = stack.dataset.attrs

    assert attrs["stack_schema_version"] == STACK_SCHEMA_VERSION == "2"
    assert attrs["looks_nominal"] == 12  # 4 azimuth x 3 range
    assert attrs["dem_ids"] == ["COP30_v1"]
    assert attrs["b_perp_gate_m"] == 1000.0

    geometry = json.loads(attrs["pair_geometry"])
    assert [g["granule_id"] for g in geometry] == attrs["granule_ids"]
    for record, expected in zip(geometry, (120.0, 200.0, 90.0), strict=True):
        assert record["source"] == "computed-from-orbit-ephemeris"
        assert abs(record["b_perp_mid_m"]) == pytest.approx(expected, abs=5.0)
        assert record["temporal_baseline_days"] == 12
        assert record["dem_id"] == "COP30_v1"
        assert {"b_perp_near_m", "b_perp_far_m"} <= record.keys()


def test_effective_looks_is_null_with_a_reason_until_measured(tmp_path, aoi):
    """ "Not measured" and "measured as absent" must never look alike."""
    cache, pairs = seed_series(tmp_path, aoi, granule_specs=[{}, {}, {}])
    stack = CoherenceStack.build(aoi, pairs, tmp_path / "stack.zarr", cache_dir=cache)
    assert stack.dataset.attrs["looks_effective"] is None
    assert "open water" in stack.dataset.attrs["looks_effective_reason"]
    # The nominal count is present but is never silently promoted to effective.
    assert stack.dataset.attrs["looks_nominal"] == 12


def test_with_effective_looks_measures_and_persists(tmp_path, aoi):
    cache, pairs = seed_series(tmp_path, aoi, granule_specs=[{}, {}, {}], rows=60, cols=60)
    store = tmp_path / "stack.zarr"
    stack = CoherenceStack.build(aoi, pairs, store, cache_dir=cache)

    # Paint a decorrelated block: 8 looks' worth of zero-coherence speckle.
    shape = stack.coherence.shape
    values = stack.coherence.values.copy()
    water = np.zeros(shape[1:], dtype=bool)
    water[:20, :20] = True
    n_water = int(water.sum())
    for t in range(shape[0]):
        values[t][water] = simulate_zero_coherence_magnitudes(8, n_water, seed=t)
    painted = CoherenceStack(stack.dataset.assign(coherence=(stack.coherence.dims, values)), aoi)
    mask = xr.DataArray(
        water, dims=("y", "x"), coords={"y": stack.coherence["y"], "x": stack.coherence["x"]}
    )

    measured = painted.with_effective_looks(mask, store=store)
    assert measured.dataset.attrs["looks_effective"] == pytest.approx(8, rel=0.1)
    assert measured.dataset.attrs["looks_effective_n_samples"] == n_water * shape[0]
    assert measured.dataset.attrs["looks_effective_reason"] is None

    # Persisted, not just returned: a reopened stack carries the measurement.
    reopened = CoherenceStack.open(store, aoi)
    assert reopened.dataset.attrs["looks_effective"] == pytest.approx(8, rel=0.1)


def test_thin_water_reference_refuses_rather_than_guessing(tmp_path, aoi):
    cache, pairs = seed_series(tmp_path, aoi, granule_specs=[{}, {}, {}])
    stack = CoherenceStack.build(aoi, pairs, tmp_path / "stack.zarr", cache_dir=cache)
    tiny = np.zeros(stack.coherence.shape[1:], dtype=bool)
    tiny[:2, :2] = True
    mask = xr.DataArray(
        tiny, dims=("y", "x"), coords={"y": stack.coherence["y"], "x": stack.coherence["x"]}
    )
    with pytest.raises(ValueError, match="at least"):
        stack.with_effective_looks(mask)


def test_dem_mismatch_excludes_the_pair_and_records_the_reason(tmp_path, aoi):
    cache, pairs = seed_series(
        tmp_path,
        aoi,
        granule_specs=[
            {},
            {"dem_reference": "COP30_v1", "dem_secondary": "COP30_v2"},
            {},
        ],
    )
    stack = CoherenceStack.build(aoi, pairs, tmp_path / "stack.zarr", cache_dir=cache)

    assert stack.coherence.sizes["time"] == 2
    assert stack.dataset.attrs["granule_ids"] == ["pair-0", "pair-2"]
    disqualified = json.loads(stack.dataset.attrs["disqualified_pairs"])
    assert len(disqualified) == 1
    assert disqualified[0]["granule_id"] == "pair-1"
    assert "dem-mismatch" in disqualified[0]["reason"]


def test_kilometre_baseline_excludes_the_pair_as_a_defect(tmp_path, aoi):
    cache, pairs = seed_series(tmp_path, aoi, granule_specs=[{}, {"b_perp_m": 4200.0}, {}])
    stack = CoherenceStack.build(aoi, pairs, tmp_path / "stack.zarr", cache_dir=cache)

    assert stack.dataset.attrs["granule_ids"] == ["pair-0", "pair-2"]
    disqualified = json.loads(stack.dataset.attrs["disqualified_pairs"])
    assert disqualified[0]["granule_id"] == "pair-1"
    assert "defect" in disqualified[0]["reason"]
    # The stacked pairs are exactly the ones that passed the gate.
    for record in json.loads(stack.dataset.attrs["pair_geometry"]):
        assert abs(record["b_perp_mid_m"]) <= 1000.0


def test_absent_look_metadata_is_recorded_as_unknown(tmp_path, aoi):
    cache, pairs = seed_series(
        tmp_path,
        aoi,
        granule_specs=[{"azimuth_looks": None, "range_looks": None}] * 3,
    )
    stack = CoherenceStack.build(aoi, pairs, tmp_path / "stack.zarr", cache_dir=cache)
    assert stack.dataset.attrs["looks_nominal"] is None
    per_granule = json.loads(stack.dataset.attrs["looks_nominal_per_granule"])
    assert set(per_granule.values()) == {None}
