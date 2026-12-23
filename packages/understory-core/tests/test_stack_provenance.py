"""Schema-2 provenance on a built stack, including the disqualification paths.

These are the end-to-end assertions behind docs/PROVENANCE.md: a stack that
cannot say how many looks it has, what baseline it was flown on, or which DEM
it was processed against cannot be interpreted, so the fields have to survive
construction and the round trip through Zarr.
"""

from __future__ import annotations

import dataclasses
import json
from datetime import datetime, timedelta

import numpy as np
import pytest
import xarray as xr
from test_geometry import straight_orbit
from understory_core.aoi import AreaOfInterest
from understory_core.discovery import GunwPair
from understory_core.geometry import GeometryDefectError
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

    # Dropping the middle pair breaks the 12-day chain, so only the longest
    # unbroken run (earliest on a tie) is stacked: no 24-day hole.
    assert stack.coherence.sizes["time"] == 1
    assert stack.dataset.attrs["granule_ids"] == ["pair-0"]
    disqualified = json.loads(stack.dataset.attrs["disqualified_pairs"])
    assert [d["granule_id"] for d in disqualified] == ["pair-1"]
    assert "dem-mismatch" in disqualified[0]["reason"]
    # The good pair left out to keep the run unbroken is not called a defect.
    excluded = json.loads(stack.dataset.attrs["excluded_pairs"])
    assert [d["granule_id"] for d in excluded] == ["pair-2"]


def test_kilometre_baseline_excludes_the_pair_as_a_defect(tmp_path, aoi):
    cache, pairs = seed_series(tmp_path, aoi, granule_specs=[{}, {"b_perp_m": 4200.0}, {}])
    stack = CoherenceStack.build(aoi, pairs, tmp_path / "stack.zarr", cache_dir=cache)

    assert stack.dataset.attrs["granule_ids"] == ["pair-0"]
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


def test_a_late_geometry_defect_poisons_the_store(tmp_path, aoi, monkeypatch):
    """The final screen finds a defect: the store is refused, not left looking done."""
    import understory_core.stack as stack_module

    cache, pairs = seed_series(tmp_path, aoi, granule_specs=[{}, {}, {}])
    real_screen = stack_module._screen_pair_geometry
    calls = []

    def screen(ordered, *args, **kwargs):
        calls.append(1)
        kept, geometries, defects = real_screen(ordered, *args, **kwargs)
        if len(calls) == 2:
            defects = [*defects, {"granule_id": "pair-1", "reason": "late defect"}]
        return kept, geometries, defects

    monkeypatch.setattr(stack_module, "_screen_pair_geometry", screen)
    store = tmp_path / "stack.zarr"
    with pytest.raises(GeometryDefectError, match="delete it and rebuild"):
        CoherenceStack.build(aoi, pairs, store, cache_dir=cache)
    with pytest.raises(GeometryDefectError, match="delete it and rebuild"):
        CoherenceStack.open(store, aoi)
    with pytest.raises(GeometryDefectError, match="delete it and rebuild"):
        CoherenceStack.build(aoi, pairs, store, cache_dir=cache)


def test_an_unfinished_store_cannot_be_opened(tmp_path, aoi, monkeypatch):
    """A build killed partway holds fewer pairs than its attributes claim."""
    import understory_core.stack as stack_module

    cache, pairs = seed_series(tmp_path, aoi, granule_specs=[{}, {}, {}])
    real_extract = stack_module.extract_coherence
    calls = []

    def killed_on_the_third(*args, **kwargs):
        calls.append(1)
        if len(calls) == 3:
            raise KeyboardInterrupt
        return real_extract(*args, **kwargs)

    monkeypatch.setattr(stack_module, "extract_coherence", killed_on_the_third)
    store = tmp_path / "stack.zarr"
    with pytest.raises(KeyboardInterrupt):
        CoherenceStack.build(aoi, pairs, store, cache_dir=cache)
    with pytest.raises(ValueError, match="never finished"):
        CoherenceStack.open(store, aoi)
    assert CoherenceStack.build(aoi, pairs, store, cache_dir=cache).coherence.sizes["time"] == 3


def test_a_build_stopped_before_provenance_is_finished_on_rerun(tmp_path, aoi):
    from understory_core.stack import _marker_path

    cache, pairs = seed_series(tmp_path, aoi, granule_specs=[{}, {}, {}])
    store = tmp_path / "stack.zarr"
    CoherenceStack.build(aoi, pairs, store, cache_dir=cache)
    # Simulate a run killed after its last append: first-pass attrs, marker
    # not yet complete.
    marker = json.loads(_marker_path(store).read_text())
    marker["complete"] = False
    _marker_path(store).write_text(json.dumps(marker))
    import zarr

    zarr.open_group(str(store), mode="a").attrs["pair_geometry"] = "unavailable"

    stack = CoherenceStack.build(aoi, pairs, store, cache_dir=cache)
    assert stack.dataset.attrs["pair_geometry"] != "unavailable"
    assert json.loads(_marker_path(store).read_text())["complete"] is True


def test_a_reprocessed_granule_at_the_same_midpoint_is_refused(tmp_path, aoi):
    cache, pairs = seed_series(tmp_path, aoi, granule_specs=[{}, {}, {}])
    store = tmp_path / "stack.zarr"
    CoherenceStack.build(aoi, pairs, store, cache_dir=cache)
    reprocessed = [pairs[0], dataclasses.replace(pairs[1], granule_id="pair-1-v2"), pairs[2]]
    with pytest.raises(ValueError, match="other granules at the same midpoints"):
        CoherenceStack.build(aoi, reprocessed, store, cache_dir=cache)


def test_a_partial_resume_refuses_a_reprocessed_granule_in_the_written_part(tmp_path, aoi):
    cache, pairs = seed_series(tmp_path, aoi, granule_specs=[{}, {}, {}])
    store = tmp_path / "stack.zarr"
    CoherenceStack.build(aoi, pairs[:2], store, cache_dir=cache)
    reprocessed = [dataclasses.replace(pairs[0], granule_id="pair-0-v2"), *pairs[1:]]
    with pytest.raises(ValueError, match="other granules at the same midpoints"):
        CoherenceStack.build(aoi, reprocessed, store, cache_dir=cache)


def test_a_marker_from_before_complete_existed_is_finished_not_trusted(tmp_path, aoi):
    from understory_core.stack import _marker_path

    cache, pairs = seed_series(tmp_path, aoi, granule_specs=[{}, {}, {}])
    store = tmp_path / "stack.zarr"
    CoherenceStack.build(aoi, pairs, store, cache_dir=cache)
    marker = json.loads(_marker_path(store).read_text())
    del marker["complete"], marker["poisoned"]
    _marker_path(store).write_text(json.dumps(marker))

    CoherenceStack.build(aoi, pairs, store, cache_dir=cache)
    assert json.loads(_marker_path(store).read_text())["complete"] is True


def test_a_resume_keeps_the_run_the_store_already_started():
    from understory_core.stack import _run_to_keep

    windows = [(1, 13), (13, 25), (25, 37), (49, 61), (61, 73), (73, 85), (85, 97)]
    pairs = [
        GunwPair(
            granule_id=f"p{i}",
            track=99,
            frame=75,
            flight_direction="DESCENDING",
            reference_start=datetime(2026, 1, 1) + timedelta(days=a - 1),
            secondary_start=datetime(2026, 1, 1) + timedelta(days=b - 1),
            url="https://example.invalid/x.h5",
            s3_url=None,
            calibration_tier="provisional",
        )
        for i, (a, b) in enumerate(windows)
    ]
    assert [p.granule_id for p in _run_to_keep(pairs, None)] == ["p3", "p4", "p5", "p6"]
    marker = {"midpoints": [str(pairs[0].midpoint)]}
    assert [p.granule_id for p in _run_to_keep(pairs, marker)] == ["p0", "p1", "p2"]


def test_effective_looks_reads_a_water_mask_stored_as_x_then_y(tmp_path, aoi):
    """The mask is put in the stack's own (y, x) order before indexing."""
    cache, pairs = seed_series(tmp_path, aoi, granule_specs=[{}, {}, {}], rows=60, cols=60)
    stack = CoherenceStack.build(aoi, pairs, tmp_path / "stack.zarr", cache_dir=cache)
    shape = stack.coherence.shape
    values = stack.coherence.values.copy()
    water = np.zeros(shape[1:], dtype=bool)
    water[:20, :] = True  # not symmetric, so a transposed read would miss it
    for t in range(shape[0]):
        values[t][water] = simulate_zero_coherence_magnitudes(8, int(water.sum()), seed=t)
    painted = CoherenceStack(stack.dataset.assign(coherence=(stack.coherence.dims, values)), aoi)
    mask = xr.DataArray(
        water, dims=("y", "x"), coords={"y": stack.coherence["y"], "x": stack.coherence["x"]}
    )
    flipped = painted.with_effective_looks(mask.transpose("x", "y"))
    assert flipped.dataset.attrs["looks_effective"] == pytest.approx(8, rel=0.1)
