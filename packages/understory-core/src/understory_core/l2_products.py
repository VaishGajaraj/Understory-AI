"""Readers for the NISAR L2 products other than GUNW: GSLC and GCOV.

GUNW's delivered coherence is 20 m (wrapped interferogram) or 80 m (unwrapped).
Events smaller than a few 20 m pixels need finer coherence, which means forming it
from GSLC, the geocoded single-look complex product (5 m to 10 m posting). GCOV
gives calibrated backscatter on a geocoded grid, the other half of change
detection when coherence is lost.

Both readers walk the HDF5 tree instead of hardcoding one path, as ``ingest``
does for GUNW, because the BETA/PROVISIONAL/validated trees are still shifting.
Both can read just a window of the frame: a frame is far larger than most areas
of interest, and a full GSLC frame is gigabytes of complex data.

GSLC coherence assumes the two granules are on the same geocoded grid with
topographic phase already compensated, so the interferogram is a plain product of
one image with the conjugate of the other. That follows the product description;
it is to be confirmed on a real pair before any number from it is reported.
"""

from __future__ import annotations

from pathlib import Path
from typing import cast

import h5py
import numpy as np
import xarray as xr

from understory_core.ingest import _find_coordinates, _find_epsg

Bounds = tuple[float, float, float, float]
"""(xmin, ymin, xmax, ymax), in the product's own projected CRS unless a
``bounds_crs`` is given."""


class BoundsOutsideGranuleError(ValueError):
    """The requested bounds do not reach any pixel of this granule.

    A ``ValueError`` so existing callers keep working; catch this subclass to
    tell "no coverage here" apart from bad arguments.
    """


def windowed_coherence(first: np.ndarray, second: np.ndarray, *, window: int) -> np.ndarray:
    """Coherence magnitude of two co-registered complex images, per pixel.

    The standard boxcar estimator, |sum(a conj b)| / sqrt(sum|a|^2 sum|b|^2), over
    a square ``window``. Biased upward for small windows, so compare only
    estimates made with the same window. NaN where under half the window is valid.
    """
    if first.shape != second.shape or first.ndim != 2:
        raise ValueError("both images must be 2-D and the same shape")
    if window < 3 or window % 2 == 0:
        raise ValueError(f"window must be an odd number of at least 3 pixels, got {window}")

    valid = np.isfinite(first) & np.isfinite(second)
    a = np.where(valid, first, 0).astype(np.complex128)
    b = np.where(valid, second, 0).astype(np.complex128)
    cross = _box_sum(a * np.conj(b), window)
    power_a = np.real(_box_sum(np.abs(a) ** 2, window))
    power_b = np.real(_box_sum(np.abs(b) ** 2, window))
    count = np.real(_box_sum(valid.astype(np.float64), window))

    with np.errstate(invalid="ignore", divide="ignore"):
        gamma = np.abs(cross) / np.sqrt(power_a * power_b)
    gamma = np.clip(gamma, 0.0, 1.0)
    gamma[(count < window * window / 2.0) | ~np.isfinite(gamma)] = np.nan
    return gamma.astype(np.float32)


def extract_gslc_coherence(
    first: Path | str,
    second: Path | str,
    *,
    window: int,
    polarization: str = "HH",
    frequency: str = "frequencyA",
    bounds: Bounds | None = None,
    bounds_crs: str | None = None,
) -> xr.DataArray:
    """Coherence between two GSLC granules of one track, on their own grid.

    Estimated before any resampling, so ``window`` means the same thing for every
    pair. ``window`` is a tunable and belongs in benchmark config. Raises if the
    two granules (or the windows read from them) are not on the same grid, and
    ``BoundsOutsideGranuleError`` if ``bounds`` miss them. ``bounds_crs`` (any
    pyproj-readable CRS, e.g. ``"EPSG:4326"``) says what CRS ``bounds`` are in;
    the window read is the product-CRS box that contains them.
    """
    layer = polarization.upper()
    a, ax, ay, a_epsg = _read_layer(first, "GSLC", layer, frequency, bounds, bounds_crs)
    b, bx, by, b_epsg = _read_layer(second, "GSLC", layer, frequency, bounds, bounds_crs)
    if (
        a_epsg != b_epsg
        or a.shape != b.shape
        or not (np.array_equal(ax, bx) and np.array_equal(ay, by))
    ):
        raise ValueError(
            "the two GSLC granules are not on the same grid; pair scenes from one track"
        )

    gamma = windowed_coherence(a, b, window=window)
    return xr.DataArray(
        gamma,
        dims=("y", "x"),
        coords={"y": ay, "x": ax},
        name="coherence",
        attrs={
            "crs": f"EPSG:{a_epsg}" if a_epsg else "unknown",
            "reference_granule": Path(first).stem,
            "secondary_granule": Path(second).stem,
            "product": "GSLC",
            "polarization": polarization.upper(),
            "frequency": frequency,
            "window_px": window,
            "nominal_looks": window * window,
            "pixel_spacing_m": float(abs(ax[1] - ax[0])) if ax.size > 1 else float("nan"),
        },
    )


def extract_gcov_backscatter(
    path: Path | str,
    *,
    polarization: str = "HHHH",
    frequency: str = "frequencyA",
    bounds: Bounds | None = None,
    bounds_crs: str | None = None,
) -> xr.DataArray:
    """One GCOV covariance term (e.g. HHHH backscatter power, linear) on its grid.

    ``bounds`` and ``bounds_crs`` work as in ``extract_gslc_coherence``.
    """
    values, x, y, epsg = _read_layer(
        path, "GCOV", polarization.upper(), frequency, bounds, bounds_crs
    )
    values = values.astype(np.float32)
    values[~np.isfinite(values)] = np.nan
    return xr.DataArray(
        values,
        dims=("y", "x"),
        coords={"y": y, "x": x},
        name="backscatter",
        attrs={
            "crs": f"EPSG:{epsg}" if epsg else "unknown",
            "granule_id": Path(path).stem,
            "product": "GCOV",
            "polarization": polarization.upper(),
            "frequency": frequency,
            "units": "linear power",
        },
    )


def _read_layer(
    path: Path | str,
    product: str,
    layer: str,
    frequency: str,
    bounds: Bounds | None,
    bounds_crs: str | None = None,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, int | None]:
    with h5py.File(path, "r") as h5:
        dataset_path = _find_layer(h5, product, layer, frequency)
        dataset = cast("h5py.Dataset", h5[dataset_path])
        x, y = _find_coordinates(h5, dataset_path, dataset.shape)
        epsg = _find_epsg(h5, dataset_path)
        if bounds is not None and bounds_crs is not None:
            bounds = _to_product_crs(bounds, bounds_crs, epsg)
        rows, cols = _window(x, y, bounds)
        values = np.asarray(dataset[rows[0] : rows[1], cols[0] : cols[1]])
    return values, x[cols[0] : cols[1]], y[rows[0] : rows[1]], epsg


def _find_layer(h5: h5py.File, product: str, layer: str, frequency: str) -> str:
    """The one dataset named ``layer`` under ``frequency`` in a ``product`` tree."""
    found: list[str] = []

    def visit(name: str, obj) -> None:
        if (
            isinstance(obj, h5py.Dataset)
            and name.rsplit("/", 1)[-1] == layer
            and f"/{product}/" in f"/{name}"
            and f"/{frequency}/" in f"/{name}"
        ):
            found.append(name)

    h5.visititems(visit)
    if len(found) != 1:
        raise KeyError(
            f"expected exactly one {product} {frequency}/{layer} dataset, found {len(found)} — "
            "not this product, or the product tree changed (record it in docs/ARCHIVE_STATUS.md)"
        )
    return found[0]


def _to_product_crs(bounds: Bounds, bounds_crs: str, epsg: int | None) -> Bounds:
    """The product-CRS box containing ``bounds``, edges densified so curvature counts."""
    if epsg is None:
        raise ValueError("this granule has no EPSG code, so bounds_crs cannot be applied")
    from pyproj import Transformer

    transformer = Transformer.from_crs(bounds_crs, f"EPSG:{epsg}", always_xy=True)
    xmin, ymin, xmax, ymax = transformer.transform_bounds(*bounds, densify_pts=21)
    return (xmin, ymin, xmax, ymax)


def _window(
    x: np.ndarray, y: np.ndarray, bounds: Bounds | None
) -> tuple[tuple[int, int], tuple[int, int]]:
    """Half-open (row, col) index ranges of pixel centres inside ``bounds``."""
    if bounds is None:
        return (0, y.size), (0, x.size)
    xmin, ymin, xmax, ymax = bounds
    if xmin >= xmax or ymin >= ymax:
        raise ValueError(f"bounds must be (xmin, ymin, xmax, ymax), got {bounds}")
    cols = np.nonzero((x >= xmin) & (x <= xmax))[0]
    rows = np.nonzero((y >= ymin) & (y <= ymax))[0]
    if cols.size == 0 or rows.size == 0:
        raise BoundsOutsideGranuleError("bounds do not overlap this granule")
    return (int(rows.min()), int(rows.max()) + 1), (int(cols.min()), int(cols.max()) + 1)


def _box_sum(values: np.ndarray, window: int) -> np.ndarray:
    """Sum over a centred square window, zero-padded at the edges."""
    half = window // 2
    table = np.cumsum(np.cumsum(np.pad(values, half), axis=0), axis=1)
    table = np.pad(table, ((1, 0), (1, 0)))
    rows, cols = values.shape
    return (
        table[window : window + rows, window : window + cols]
        - table[:rows, window : window + cols]
        - table[window : window + rows, :cols]
        + table[:rows, :cols]
    )
