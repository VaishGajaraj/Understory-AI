"""Resumable construction of projected NISAR coherence time-series stacks."""

from __future__ import annotations

import json
import logging
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import cast

import numpy as np
import pandas as pd
import xarray as xr
from shapely.geometry import mapping
from shapely.ops import transform as shapely_transform

from understory_core.aoi import AreaOfInterest
from understory_core.discovery import GunwPair, consecutive_runs, dedupe_pairs, longest_run
from understory_core.geometry import (
    B_PERP_DEFECT_METERS,
    GeometryDefectError,
    PairGeometry,
    pair_geometry_from_granule,
)
from understory_core.ingest import extract_coherence, read_layer_grid
from understory_core.manifest import IngestManifest
from understory_core.radiometry import estimate_effective_looks

logger = logging.getLogger(__name__)

# Pairs in one frame group should share the NISAR SDS fixed grid. A larger
# offset is a geometry error, not an invitation to silently resample the data.
GRID_TOLERANCE_FRACTION = 0.01
DEFAULT_SPATIAL_CHUNK = 512

# The stack's own attrs schema. 2 adds radiometric and geometric provenance:
# looks_nominal / looks_effective, per-pair ephemeris-derived geometry, and
# the pair-disqualification record (see docs/PROVENANCE.md).
STACK_SCHEMA_VERSION = "2"


class CoherenceStack:
    """Zarr-backed per-pixel coherence time series over one AOI."""

    def __init__(self, dataset: xr.Dataset, aoi: AreaOfInterest):
        self.dataset = dataset
        self.aoi = aoi

    @property
    def coherence(self) -> xr.DataArray:
        """(time, y, x) coherence values, float32 in [0, 1]."""
        return self.dataset["coherence"]

    @property
    def valid(self) -> xr.DataArray | None:
        """Optional (y, x) boolean mask of pixels trusted for detection."""
        if "valid" in self.dataset:
            return self.dataset["valid"]
        return None

    @property
    def crs(self) -> str:
        """Canonical CRS of the raster grid."""
        crs = str(self.dataset.attrs.get("crs", self.coherence.attrs.get("crs", "unknown")))
        if crs == "unknown" and _coords_look_geographic(self.coherence):
            return "EPSG:4326"
        return crs

    def with_valid_mask(self, mask: xr.DataArray) -> CoherenceStack:
        """Return a copy carrying a (y, x) validity mask aligned to the grid."""
        aligned = mask.astype(bool)
        if set(aligned.dims) != {"y", "x"}:
            raise ValueError(f"valid mask must be (y, x); got dims {aligned.dims}")
        aligned = aligned.reindex_like(self.coherence.isel(time=0), method=None)
        dataset = self.dataset.copy()
        dataset["valid"] = aligned.fillna(False)
        return CoherenceStack(dataset, self.aoi)

    @classmethod
    def build(
        cls,
        aoi: AreaOfInterest,
        pairs: list[GunwPair],
        store: Path | str,
        *,
        cache_dir: Path | str | None = None,
        resolution_m: int = 20,
        polarization: str = "HH",
        frequency: str = "frequencyA",
        spatial_chunk: int = DEFAULT_SPATIAL_CHUNK,
    ) -> CoherenceStack:
        """Build or resume one scientifically frozen coherence stack.

        Pairs must share frame geometry and calibration tier. Each clipped
        raster is appended independently, bounding peak memory to roughly one
        granule. A sidecar build marker records the committed prefix so a
        repeated command is idempotent and an interrupted append is refused
        rather than trusted.
        """
        if not pairs:
            raise ValueError("CoherenceStack.build requires at least one GUNW pair")
        frame_keys = {pair.frame_key for pair in pairs}
        if len(frame_keys) > 1:
            raise ValueError(
                f"pairs span {len(frame_keys)} frame groups {sorted(frame_keys)}; "
                "build one stack per frame group (see discovery.group_by_frame)"
            )
        tiers = {pair.calibration_tier for pair in pairs}
        if len(tiers) > 1:
            raise ValueError(
                f"pairs span calibration tiers {sorted(tiers)}; processor differences between "
                "tiers can resemble landscape change, so build a separate stack per tier"
            )

        cache = Path(cache_dir) if cache_dir else Path("data/scratch/granules")
        ordered = sorted(dedupe_pairs(pairs), key=lambda pair: pair.midpoint)
        runs_before = len(consecutive_runs(ordered))
        ordered, geometries, disqualifications = _screen_pair_geometry(
            ordered,
            cache,
            resolution_m=resolution_m,
            polarization=polarization,
            frequency=frequency,
        )
        if not ordered:
            raise GeometryDefectError(
                f"every pair is disqualified on its geometry: {disqualifications}"
            )
        excluded: list[dict[str, str]] = []
        if len(consecutive_runs(ordered)) > runs_before:
            # Screening dropped a pair from inside a run, leaving a 24-day hole
            # the rolling baseline would average across. Keep one unbroken run:
            # the one an existing store already started, else the longest.
            survivors = _run_to_keep(ordered, _read_marker(Path(store)))
            logger.warning(
                "geometry screening broke the pair chain; stacking one unbroken run of "
                "%d of %d surviving pairs",
                len(survivors),
                len(ordered),
            )
            kept = {pair.granule_id for pair in survivors}
            excluded = [
                {
                    "granule_id": pair.granule_id,
                    "reason": "outside the unbroken run kept after geometry screening",
                }
                for pair in ordered
                if pair.granule_id not in kept
            ]
            ordered = survivors
        midpoints = cast("list[pd.Timestamp]", [pd.Timestamp(pair.midpoint) for pair in ordered])
        duplicates = {timestamp for timestamp in midpoints if midpoints.count(timestamp) > 1}
        if duplicates:
            raise ValueError(
                f"pairs share midpoint(s) {sorted(str(value) for value in duplicates)}; "
                "deduplicate the pair list before building a time series"
            )

        store_path = Path(store)
        frame_key = next(iter(frame_keys))
        tier = next(iter(tiers))
        layer = {
            "resolution_m": resolution_m,
            "polarization": polarization.upper(),
            "frequency": frequency,
        }
        committed = _resume_point(store_path, midpoints, frame_key, tier, layer)
        if committed > 0:
            _, stored_attrs = _grid_and_attrs_of(store_path)
            stored_ids = list(stored_attrs.get("granule_ids") or [])[:committed]
            wanted_ids = [pair.granule_id for pair in ordered[:committed]]
            if stored_ids != wanted_ids:
                raise ValueError(
                    f"stack store {store_path} holds other granules at the same midpoints "
                    "(a reprocessed granule?); delete it and rebuild"
                )
        if committed == len(ordered):
            marker = _read_marker(store_path) or {}
            # A marker written before "complete" existed cannot vouch that the
            # final screen ran; finishing again is harmless on a done store.
            if marker.get("complete") is True:
                logger.info("stack already complete at %s (%d timesteps)", store_path, committed)
                return cls.open(store_path, aoi)
            # Every timestep is in, but the run stopped before the final
            # geometry screen and provenance: finish those now.
            logger.info("finishing %s: final geometry screen and provenance", store_path)
            _finish_build(
                store_path,
                ordered,
                stored_attrs,
                disqualifications,
                midpoints,
                frame_key,
                tier,
                layer,
                cache=cache,
                resolution_m=resolution_m,
                polarization=polarization,
                frequency=frequency,
            )
            return cls.open(store_path, aoi)

        grid: GridSpec | None = None
        attrs: dict = {}
        if committed > 0:
            grid, attrs = _grid_and_attrs_of(store_path)

        attrs.update(
            {
                "stack_schema_version": STACK_SCHEMA_VERSION,
                "aoi": aoi.name,
                "track": ordered[0].track,
                "frame": ordered[0].frame,
                "flight_direction": ordered[0].flight_direction,
                "calibration_tiers": tier,
                "n_pairs": len(ordered),
                "resolution_m": resolution_m,
                "polarization": polarization.upper(),
                "frequency": frequency,
                "granule_ids": [pair.granule_id for pair in ordered],
                "excluded_pairs": json.dumps(excluded),
                **_provenance_attrs(ordered, geometries, disqualifications),
            }
        )

        for index in range(committed, len(ordered)):
            pair = ordered[index]
            raster = extract_coherence(
                pair,
                cache_dir=cache,
                resolution_m=resolution_m,
                polarization=polarization,
                frequency=frequency,
            )
            raster = _clip_to_aoi(raster, aoi)
            if grid is None:
                grid = GridSpec.of(raster)
                attrs["crs"] = raster.attrs.get("crs", "unknown")
            else:
                raster = _align_to(raster, grid, pair.granule_id)

            step = raster.expand_dims(time=[midpoints[index]]).to_dataset(name="coherence")
            step = step.chunk({"time": 1, "y": spatial_chunk, "x": spatial_chunk})
            step.attrs = attrs
            if index == 0:
                store_path.parent.mkdir(parents=True, exist_ok=True)
                # Pin the time encoding: real GUNW midpoints carry sub-day
                # (even half-second) components, and letting xarray infer
                # "days since ..." units from the first step corrupts the
                # axis on append #1 and crashes on append #2. Microseconds
                # since epoch represents every midpoint exactly.
                step.to_zarr(
                    store_path,
                    mode="w",
                    encoding={"time": {"units": "microseconds since 1970-01-01", "dtype": "int64"}},
                )
            else:
                step.to_zarr(store_path, mode="a", append_dim="time")
            _write_marker(
                store_path,
                midpoints[: index + 1],
                frame_key,
                tier,
                layer,
                complete=False,
            )
            logger.info("stacked %d/%d %s", index + 1, len(ordered), pair.granule_id)

        _finish_build(
            store_path,
            ordered,
            attrs,
            disqualifications,
            midpoints,
            frame_key,
            tier,
            layer,
            cache=cache,
            resolution_m=resolution_m,
            polarization=polarization,
            frequency=frequency,
        )
        return cls.open(store_path, aoi)

    @classmethod
    def open(cls, store: Path | str, aoi: AreaOfInterest) -> CoherenceStack:
        """Open an existing stack without recomputing.

        A store whose build found a geometry defect after stacking is refused:
        it holds a pair the metadata disqualifies. So is one whose build never
        finished: it holds fewer pairs than its attributes claim, or pairs that
        were never screened. A store with no marker was not made by ``build``.
        """
        marker = _read_marker(Path(store))
        if marker is not None and marker.get("poisoned"):
            raise GeometryDefectError(
                f"stack store {store} holds a pair disqualified on its geometry; "
                "delete it and rebuild"
            )
        if marker is not None and marker.get("complete") is not True:
            raise ValueError(
                f"stack store {store} was never finished ({marker.get('committed', 0)} pair(s) "
                "written); run the same build again to finish it"
            )
        return cls(xr.open_zarr(store), aoi)

    def with_effective_looks(
        self, water_mask: xr.DataArray, *, store: Path | str | None = None
    ) -> CoherenceStack:
        """Measure and attach effective looks from a zero-coherence region.

        ``water_mask`` is a (y, x) boolean selecting open water — the only
        surface whose true coherence is known a priori (zero), which is what
        makes the estimate an inversion rather than an assumption. Samples are
        pooled across every pair. When ``store`` is given the measurement is
        persisted into the stack on disk so downstream products inherit it.
        """
        aligned = water_mask.astype(bool).reindex_like(self.coherence.isel(time=0), method=None)
        # Positional indexing below, so put the mask in the stack's own order.
        frame_dims = self.coherence.isel(time=0).dims
        mask = np.asarray(aligned.fillna(False).transpose(*frame_dims).values, dtype=bool)
        # One timestep at a time: a year of one frame does not fit in memory,
        # and only the water pixels are needed.
        pieces = []
        for t in range(self.coherence.sizes["time"]):
            values = np.asarray(self.coherence.isel(time=t).values)[mask]
            pieces.append(values[np.isfinite(values)])
        samples = np.concatenate(pieces) if pieces else np.empty(0)
        estimate = estimate_effective_looks(samples)
        dataset = self.dataset.copy()
        dataset.attrs.update(
            {
                "looks_effective": estimate.looks_effective,
                "looks_effective_n_samples": estimate.n_samples,
                "looks_effective_mean_zero_coherence": estimate.mean_zero_coherence,
                "looks_effective_method": estimate.method,
                "looks_effective_reason": None,
            }
        )
        if store is not None:
            _update_stack_attrs(Path(store), dataset.attrs)
        return CoherenceStack(dataset, self.aoi)


def _run_to_keep(pairs: list[GunwPair], marker: dict | None) -> list[GunwPair]:
    """The unbroken run to stack after screening split the pair chain.

    An existing store pins it: the run holding the first midpoint already
    written, so a resume keeps extending what is on disk even when more
    cached granules change which run is longest. Otherwise the longest.
    """
    runs = consecutive_runs(pairs)
    written = (marker or {}).get("midpoints") or []
    if written:
        first = pd.Timestamp(written[0])
        for run in runs:
            if any(pd.Timestamp(pair.midpoint) == first for pair in run):
                return run
    return longest_run(pairs)


def _finish_build(
    store_path: Path,
    ordered: list[GunwPair],
    attrs: dict,
    disqualifications: list[dict[str, str]],
    midpoints: Sequence[pd.Timestamp],
    frame_key: tuple[int, int, str],
    tier: str,
    layer: dict,
    *,
    cache: Path,
    resolution_m: int,
    polarization: str,
    frequency: str,
) -> None:
    """Final geometry screen and provenance, then mark the build complete.

    The up-front screen can only read granules the cache already held; by now
    every granule is on disk, so geometry that was unavailable is computable,
    and a defect that was invisible up front becomes visible. A defect found
    here poisons the store (``open`` and resume both refuse it) and fails the
    build loudly, rather than leaving a stack that silently contains a bad
    pair. The granule is cached now, so a rebuild's up-front screen excludes it.
    """
    _, resolved, late_defects = _screen_pair_geometry(
        ordered,
        cache,
        resolution_m=resolution_m,
        polarization=polarization,
        frequency=frequency,
    )
    if late_defects:
        _write_marker(store_path, midpoints, frame_key, tier, layer, complete=False, poisoned=True)
        raise GeometryDefectError(
            f"{store_path}: {len(late_defects)} stacked pair(s) are disqualified on "
            f"full metadata: {late_defects}. The stack as written must not be used: delete "
            "it and rebuild; the granules are cached now, so the rebuild excludes them."
        )
    attrs = dict(attrs)
    attrs.update(_provenance_attrs(ordered, resolved, disqualifications))
    _update_stack_attrs(store_path, attrs)
    _write_marker(store_path, midpoints, frame_key, tier, layer, complete=True)


def _screen_pair_geometry(
    pairs: list[GunwPair],
    cache: Path,
    *,
    resolution_m: int,
    polarization: str,
    frequency: str,
) -> tuple[list[GunwPair], PairScreening, list[dict[str, str]]]:
    """Compute per-pair geometry and drop pairs the metadata disqualifies.

    Reads only granules the ingest manifest already vouches for; it never
    initiates a fetch, so screening cannot turn a metadata question into a
    download. A pair whose granule is not yet cached is kept with geometry
    recorded as unavailable — absence of metadata is not evidence of a defect
    — and the post-build pass revisits it once the bytes are local.

    Returns (surviving pairs, geometry by granule id, disqualifications).
    """
    manifest = IngestManifest.for_cache(cache)
    kept: list[GunwPair] = []
    geometries: dict[str, PairGeometry] = {}
    nominal_looks: dict[str, int | None] = {}
    disqualifications: list[dict[str, str]] = []
    for pair in pairs:
        path = manifest.intact(pair.granule_id)
        if path is None:
            kept.append(pair)
            continue
        try:
            x, y, crs, looks = read_layer_grid(
                path,
                resolution_m=resolution_m,
                polarization=polarization,
                frequency=frequency,
            )
            geometry, reason = pair_geometry_from_granule(
                path,
                granule_id=pair.granule_id,
                temporal_baseline_days=pair.temporal_baseline_days,
                grid_x=x,
                grid_y=y,
                crs=crs,
            )
        except (KeyError, OSError, ValueError) as error:
            # Unreadable metadata is recorded, not fatal: the coherence layer
            # may still be perfectly good, and the provenance record says the
            # geometry could not be derived.
            logger.warning("geometry unavailable for %s: %s", pair.granule_id, error)
            kept.append(pair)
            continue
        if reason is not None:
            logger.warning("disqualified %s: %s", pair.granule_id, reason)
            disqualifications.append({"granule_id": pair.granule_id, "reason": reason})
            continue
        nominal_looks[pair.granule_id] = _nominal_look_count(looks)
        if geometry is not None:
            geometries[pair.granule_id] = geometry
        kept.append(pair)
    if not kept and pairs:
        raise GeometryDefectError(
            f"every pair was disqualified by geometry screening: {disqualifications}"
        )
    return (
        kept,
        PairScreening(geometries=geometries, nominal_looks=nominal_looks),
        disqualifications,
    )


def _nominal_look_count(looks: dict[str, int | None]) -> int | None:
    """Azimuth x range multilook factors, or None when the product is silent."""
    azimuth, range_looks = looks.get("azimuth"), looks.get("range")
    if azimuth is None or range_looks is None:
        return None
    return int(azimuth) * int(range_looks)


@dataclass(frozen=True)
class PairScreening:
    """What screening learned per granule: geometry and nominal looks."""

    geometries: dict[str, PairGeometry]
    nominal_looks: dict[str, int | None]


def _provenance_attrs(
    pairs: list[GunwPair],
    screening: PairScreening,
    disqualifications: list[dict[str, str]],
) -> dict:
    """Radiometric and geometric provenance, as JSON-safe stack attributes.

    Per-pair geometry is stored as a list parallel to ``granule_ids`` so a
    reader can join them positionally without parsing granule names.
    """
    per_pair = [
        screening.geometries[pair.granule_id].model_dump(mode="json")
        if pair.granule_id in screening.geometries
        else {"granule_id": pair.granule_id, "source": "unavailable"}
        for pair in pairs
    ]
    dem_ids = sorted({g.dem_id for g in screening.geometries.values() if g.dem_id})
    looks = sorted({v for v in screening.nominal_looks.values() if v is not None})
    return {
        "pair_geometry": json.dumps(per_pair),
        "disqualified_pairs": json.dumps(disqualifications),
        "dem_ids": dem_ids,
        "b_perp_gate_m": B_PERP_DEFECT_METERS,
        "looks_nominal": looks[0] if len(looks) == 1 else None,
        "looks_nominal_per_granule": json.dumps(screening.nominal_looks),
        # Effective looks are measured against a zero-coherence reference, which
        # stack construction does not have; `with_effective_looks` fills them
        # in. Recorded as null-with-reason so a downstream consumer can never
        # mistake "not measured" for "measured and absent" — and never silently
        # substitute the nominal count, which oversampling inflates.
        "looks_effective": None,
        "looks_effective_reason": (
            "no zero-coherence (open water) reference supplied; call "
            "CoherenceStack.with_effective_looks to measure it"
        ),
    }


def _update_stack_attrs(store: Path, attrs: dict) -> None:
    """Write group attributes onto an existing Zarr store.

    Attributes are set when the first timestep is written, but provenance that
    only becomes knowable after every granule is local has to be written back.
    """
    import zarr

    # Written verbatim, nulls included: "measured and absent" and "not
    # measured" are different claims, and both have to survive the round trip.
    zarr.open_group(str(store), mode="a").attrs.update(dict(attrs))


def _marker_path(store: Path) -> Path:
    return Path(str(store) + ".build.json")


def _write_marker(
    store: Path,
    midpoints: Sequence[pd.Timestamp],
    frame_key: tuple[int, int, str],
    tier: str,
    layer: dict,
    *,
    complete: bool,
    poisoned: bool = False,
) -> None:
    """Record committed timesteps atomically after each successful append.

    ``complete`` turns true only after the final geometry screen and the
    provenance write; ``poisoned`` marks a store that screen disqualified.
    """
    marker = {
        "schema_version": "1",
        "complete": complete,
        "poisoned": poisoned,
        "committed": len(midpoints),
        "midpoints": [pd.Timestamp(midpoint).isoformat() for midpoint in midpoints],
        "frame_key": list(frame_key),
        "calibration_tier": tier,
        "layer": layer,
    }
    path = _marker_path(store)
    temporary = path.parent / (path.name + ".tmp")
    temporary.write_text(json.dumps(marker))
    temporary.replace(path)


def _read_marker(store: Path) -> dict | None:
    path = _marker_path(store)
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text())
    except (json.JSONDecodeError, OSError):
        return None


def _resume_point(
    store: Path,
    midpoints: Sequence[pd.Timestamp],
    frame_key: tuple[int, int, str],
    tier: str,
    layer: dict,
) -> int:
    """Return the verified committed prefix length, or reject ambiguous state."""
    if not store.exists():
        return 0
    marker = _read_marker(store)
    if marker is None:
        raise ValueError(f"stack store {store} has no build marker; delete it and rebuild")
    if marker.get("poisoned"):
        raise GeometryDefectError(
            f"stack store {store} holds a pair disqualified on its geometry; delete it and rebuild"
        )

    committed = int(marker.get("committed", 0))
    try:
        with xr.open_zarr(store, consolidated=False) as existing:
            store_times = pd.DatetimeIndex(pd.to_datetime(existing.time.values))
            coherence_steps = int(existing["coherence"].sizes["time"])
    except ValueError as error:
        if "conflicting sizes" in str(error):
            raise ValueError(
                f"stack store {store} is torn after an interrupted append; delete it and rebuild"
            ) from error
        raise
    if coherence_steps != len(store_times) or len(store_times) != committed:
        raise ValueError(
            f"stack store {store} disagrees with its build marker after an interrupted append; "
            "delete it and rebuild"
        )
    if committed > len(midpoints):
        raise ValueError(
            f"stack store {store} has more timesteps than the supplied pair list; "
            "delete it and rebuild"
        )
    if marker.get("calibration_tier") != tier:
        raise ValueError(
            f"stack store {store} was built at tier "
            f"{marker.get('calibration_tier')!r}, not {tier!r}"
        )
    if marker.get("layer") != layer:
        raise ValueError(
            f"stack store {store} was built from layer {marker.get('layer')!r}, not {layer!r}"
        )
    recorded_frame = marker.get("frame_key")
    frame_tuple = tuple(recorded_frame) if isinstance(recorded_frame, list | tuple) else None
    if frame_tuple != frame_key:
        raise ValueError(
            f"stack store {store} was built for frame {frame_tuple or recorded_frame!r}, "
            f"not {frame_key}"
        )
    expected = pd.DatetimeIndex([pd.Timestamp(value) for value in midpoints[:committed]])
    if not store_times.equals(expected):
        raise ValueError(
            f"stack store {store} does not match the leading pairs of this list; "
            "delete it and rebuild"
        )
    return committed


def _grid_and_attrs_of(store: Path) -> tuple[GridSpec, dict]:
    with xr.open_zarr(store, consolidated=False) as existing:
        grid = GridSpec(y=np.asarray(existing["y"].values), x=np.asarray(existing["x"].values))
        attrs = dict(existing.attrs)
    return grid, attrs


def _clip_to_aoi(raster: xr.DataArray, aoi: AreaOfInterest) -> xr.DataArray:
    """Clip geographic or projected GUNW data without changing its native CRS."""
    crs = raster.attrs.get("crs", "unknown")
    if crs in ("unknown", None) or _coords_look_geographic(raster):
        clipped = _clip_geographic(raster, aoi)
    else:
        try:
            import rioxarray  # noqa: F401
            from pyproj import Transformer
        except ImportError as error:  # pragma: no cover - declared dependencies
            raise RuntimeError("rioxarray and pyproj are required for projected GUNW") from error

        transformer = Transformer.from_crs("EPSG:4326", str(crs), always_xy=True)
        projected = shapely_transform(transformer.transform, aoi.shape)
        clipped = (
            raster.rio.write_crs(str(crs), inplace=False)
            .rio.write_nodata(np.nan, inplace=False)
            .rio.clip([mapping(projected)], crs=str(crs), drop=True)
        )
        clipped.attrs = dict(raster.attrs)
    if clipped.sizes["x"] == 0 or clipped.sizes["y"] == 0:
        raise ValueError(
            f"granule {raster.attrs.get('granule_id', '?')} does not overlap AOI {aoi.name!r}"
        )
    return clipped


def _clip_geographic(raster: xr.DataArray, aoi: AreaOfInterest) -> xr.DataArray:
    min_x, min_y, max_x, max_y = aoi.shape.bounds
    x_ascending = bool(raster["x"].values[-1] >= raster["x"].values[0])
    y_ascending = bool(raster["y"].values[-1] >= raster["y"].values[0])
    return raster.sel(
        x=slice(min_x, max_x) if x_ascending else slice(max_x, min_x),
        y=slice(min_y, max_y) if y_ascending else slice(max_y, min_y),
    )


def _coords_look_geographic(raster: xr.DataArray) -> bool:
    x = raster["x"].values
    y = raster["y"].values
    return bool(np.nanmax(np.abs(x)) <= 180 and np.nanmax(np.abs(y)) <= 90)


@dataclass(frozen=True)
class GridSpec:
    """Coordinate vectors defining one frame group's fixed raster lattice."""

    y: np.ndarray
    x: np.ndarray

    @classmethod
    def of(cls, raster: xr.DataArray) -> GridSpec:
        return cls(y=np.asarray(raster["y"].values), x=np.asarray(raster["x"].values))

    def vector(self, dimension: str) -> np.ndarray:
        return self.y if dimension == "y" else self.x

    def spacing(self, dimension: str) -> float:
        vector = self.vector(dimension)
        if vector.size < 2:
            return 0.0
        return abs(float(vector[1] - vector[0]))


def _align_to(raster: xr.DataArray, grid: GridSpec, granule_id: str) -> xr.DataArray:
    """Align compatible extents on one fixed frame lattice without resampling."""
    if _grids_match(raster, grid):
        return raster.assign_coords(y=grid.y, x=grid.x)

    for dimension in ("y", "x"):
        spacing = grid.spacing(dimension)
        if spacing == 0.0 or raster.sizes[dimension] == 0:
            continue
        offset = abs(float(raster[dimension].values[0] - grid.vector(dimension)[0]))
        phase = offset % spacing
        phase = min(phase, spacing - phase)
        if phase > spacing * GRID_TOLERANCE_FRACTION:
            raise ValueError(
                f"granule {granule_id} is off the stack grid in {dimension}: "
                f"phase {phase:.6g}, pixel spacing {spacing:.6g}"
            )

    aligned = raster
    for dimension, vector in (("y", grid.y), ("x", grid.x)):
        spacing = grid.spacing(dimension)
        tolerance = spacing / 2 if spacing else None
        aligned = aligned.reindex({dimension: vector}, method="nearest", tolerance=tolerance)
    aligned.attrs = dict(raster.attrs)
    return aligned


def _grids_match(raster: xr.DataArray, grid: GridSpec) -> bool:
    for dimension in ("y", "x"):
        vector = grid.vector(dimension)
        if raster.sizes[dimension] != vector.size:
            return False
        tolerance = grid.spacing(dimension) * GRID_TOLERANCE_FRACTION
        if not np.allclose(raster[dimension].values, vector, rtol=0, atol=tolerance):
            return False
    return True
