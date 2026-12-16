"""GSLC coherence and GCOV backscatter readers, against fabricated L2-structure HDF5."""

from pathlib import Path

import h5py
import numpy as np
import pytest
from understory_core.l2_products import (
    _box_sum,
    extract_gcov_backscatter,
    extract_gslc_coherence,
    windowed_coherence,
)

GSLC_ROOT = "science/LSAR/GSLC/grids/frequencyA"
GCOV_ROOT = "science/LSAR/GCOV/grids/frequencyA"


def speckle(rng: np.random.Generator, shape: tuple[int, int]) -> np.ndarray:
    return (rng.normal(size=shape) + 1j * rng.normal(size=shape)) / np.sqrt(2)


def write_product(
    path: Path, root: str, name: str, data: np.ndarray, spacing: float = 5.0, x0: float = 500_000.0
) -> None:
    rows, cols = data.shape
    with h5py.File(path, "w") as h5:
        group = h5.create_group(root)
        group[name] = data
        group["xCoordinates"] = x0 + spacing * np.arange(cols)
        group["yCoordinates"] = 2_000_000.0 - spacing * np.arange(rows)
        group["projection"] = np.int32(32618)
        group["projection"].attrs["epsg_code"] = 32618


def test_box_sum_matches_a_direct_sum():
    values = np.arange(20.0).reshape(4, 5)
    padded = np.pad(values, 1)
    expected = np.array([[padded[i : i + 3, j : j + 3].sum() for j in range(5)] for i in range(4)])
    assert np.allclose(_box_sum(values, 3), expected)


def test_windowed_coherence_known_values():
    rng = np.random.default_rng(0)
    image, noise = speckle(rng, (200, 200)), speckle(rng, (200, 200))

    same = windowed_coherence(image, image * np.exp(0.7j), window=5)
    assert np.allclose(same[np.isfinite(same)], 1.0, atol=1e-5)
    assert np.isfinite(same[2:-2, 2:-2]).all()

    assert np.nanmean(windowed_coherence(image, noise, window=5)) < 0.25
    mixed = 0.6 * image + 0.8 * noise  # true coherence 0.6
    assert abs(np.nanmean(windowed_coherence(image, mixed, window=15)) - 0.6) < 0.03


def test_windowed_coherence_checks_inputs():
    image = np.ones((10, 10), dtype=complex)
    with pytest.raises(ValueError):
        windowed_coherence(image, image[:5], window=5)
    with pytest.raises(ValueError):
        windowed_coherence(image, image, window=4)


def test_gslc_pair_coherence_and_window(tmp_path: Path):
    rng = np.random.default_rng(1)
    ground = speckle(rng, (60, 80)).astype(np.complex64)
    for name, data in (("a", ground), ("b", ground), ("c", speckle(rng, (60, 80)))):
        write_product(tmp_path / f"{name}.h5", GSLC_ROOT, "HH", data.astype(np.complex64))

    stable = extract_gslc_coherence(tmp_path / "a.h5", tmp_path / "b.h5", window=5)
    assert stable.shape == (60, 80)
    assert stable.attrs["crs"] == "EPSG:32618"
    assert stable.attrs["nominal_looks"] == 25
    assert stable.attrs["pixel_spacing_m"] == 5.0
    assert float(stable.mean()) > 0.99

    changed = extract_gslc_coherence(tmp_path / "a.h5", tmp_path / "c.h5", window=5)
    assert float(changed.mean()) < 0.3

    clipped = extract_gslc_coherence(
        tmp_path / "a.h5",
        tmp_path / "b.h5",
        window=5,
        bounds=(500_050.0, 1_999_900.0, 500_150.0, 1_999_980.0),
    )
    assert clipped.shape == (17, 21)
    assert float(clipped.x.min()) == 500_050.0


def test_gslc_pair_refuses_different_grids(tmp_path: Path):
    rng = np.random.default_rng(2)
    data = speckle(rng, (20, 20)).astype(np.complex64)
    write_product(tmp_path / "a.h5", GSLC_ROOT, "HH", data)
    write_product(tmp_path / "b.h5", GSLC_ROOT, "HH", data, x0=500_002.5)
    with pytest.raises(ValueError, match="same grid"):
        extract_gslc_coherence(tmp_path / "a.h5", tmp_path / "b.h5", window=5)


def test_gcov_backscatter_reads_the_layer(tmp_path: Path):
    data = np.full((30, 40), 0.2, dtype=np.float32)
    data[0, 0] = np.inf
    write_product(tmp_path / "g.h5", GCOV_ROOT, "HHHH", data, spacing=20.0)

    backscatter = extract_gcov_backscatter(tmp_path / "g.h5")
    assert backscatter.shape == (30, 40)
    assert np.isnan(backscatter.values[0, 0])
    assert np.allclose(backscatter.values[1:], 0.2)
    assert backscatter.attrs["units"] == "linear power"

    with pytest.raises(KeyError):
        extract_gcov_backscatter(tmp_path / "g.h5", polarization="HVHV")
    with pytest.raises(ValueError, match="overlap"):
        extract_gcov_backscatter(tmp_path / "g.h5", bounds=(0.0, 0.0, 10.0, 10.0))


def test_bounds_in_another_crs(tmp_path: Path):
    data = np.arange(30 * 40, dtype=np.float32).reshape(30, 40)
    write_product(tmp_path / "g.h5", GCOV_ROOT, "HHHH", data, spacing=20.0)
    full = extract_gcov_backscatter(tmp_path / "g.h5")
    from pyproj import Transformer

    to_lonlat = Transformer.from_crs("EPSG:32618", "EPSG:4326", always_xy=True)
    xmin, xmax = float(full.x[10]), float(full.x[20])
    ymin, ymax = sorted((float(full.y[5]), float(full.y[15])))
    lon0, lat0 = to_lonlat.transform(xmin, ymin)
    lon1, lat1 = to_lonlat.transform(xmax, ymax)

    clipped = extract_gcov_backscatter(
        tmp_path / "g.h5", bounds=(lon0, lat0, lon1, lat1), bounds_crs="EPSG:4326"
    )
    # The product-CRS box around a lon/lat box is never smaller than the original.
    assert float(clipped.x.min()) <= xmin and float(clipped.x.max()) >= xmax
    assert float(clipped.y.min()) <= ymin and float(clipped.y.max()) >= ymax
    assert clipped.shape[1] <= 13 and clipped.shape[0] <= 13


def test_missing_bounds_raise_a_specific_error(tmp_path: Path):
    from understory_core.l2_products import BoundsOutsideGranuleError

    data = np.full((10, 10), 0.2, dtype=np.float32)
    write_product(tmp_path / "g.h5", GCOV_ROOT, "HHHH", data, spacing=20.0)
    with pytest.raises(BoundsOutsideGranuleError):
        extract_gcov_backscatter(
            tmp_path / "g.h5", bounds=(0.0, 0.0, 1.0, 1.0), bounds_crs="EPSG:4326"
        )
    with pytest.raises(ValueError):  # still a ValueError for older callers
        extract_gcov_backscatter(tmp_path / "g.h5", bounds=(0.0, 0.0, 10.0, 10.0))
