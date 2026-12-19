"""Real coherence statistics from public, credential-free products.

NISAR stacks need an Earthdata sign-in. Three public products that need none
already answer questions the detector depends on, at C-band:

- the Global Seasonal Sentinel-1 Interferometric Coherence and Backscatter
  data set (Kellndorfer et al. 2022, Scientific Data 9:73,
  doi:10.1038/s41597-022-01189-6; CC BY 4.0): seasonal median VV coherence
  for 6, 12, 18, 24, 36 and 48-day pairs, December 2019 to November 2020, on
  a 3-arcsecond grid, with a per-pixel fit of
  ``gamma(t) = (1 - rho_inf) * exp(-t / tau) + rho_inf``.
  Stored as DN = coherence x 100 (uint8) and DN = rho, tau, rmse x 1000
  (uint16); DN 0 is no-data. Coherence used at least 324 looks, so the
  estimator floor for incoherent ground is about 0.05;
- ESA WorldCover 2020 v100 (10 m land cover, CC BY 4.0);
- Hansen et al. Global Forest Change v1.11 (2000 tree cover and the year of
  loss, 2001-2023, 30 m; CC BY 4.0).

The analysis aggregates every product onto the coherence grid and reports,
per land-cover class and per forest-loss history, the distribution of
coherence by season and repeat interval, plus a decay fit. It also scores how well
one 12-day seasonal coherence value separates cells cleared in 2020 from
stable forest (``detection_scores``). Everything here
is C-band. NISAR is L-band, which decorrelates more slowly over vegetation,
so C-band decay constants are a lower bound for what NISAR will see, not an
estimate of it. That bound, and the direction of the coherence change after
a clearing, are what this module measures.
"""

from __future__ import annotations

import json
import math
import warnings
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.errors import RasterioIOError
from rasterio.transform import Affine
from rasterio.warp import reproject
from rasterio.windows import from_bounds
from scipy.stats import rankdata

from understory_core.thresholds import calibrate, flagged_share

GSSIC_BASE = (
    "https://sentinel-1-global-coherence-earthbigdata.s3.us-west-2.amazonaws.com/data/tiles"
)
WORLDCOVER_ROOT = "https://esa-worldcover.s3.eu-central-1.amazonaws.com"
WORLDCOVER_VERSIONS = {2020: "v100", 2021: "v200"}
WORLDCOVER_BASE = f"{WORLDCOVER_ROOT}/v100/2020/map"
HANSEN_BASE = "https://storage.googleapis.com/earthenginepartners-hansen/GFC-2023-v1.11"

SEASONS = ("winter", "spring", "summer", "fall")
SEASON_MONTHS = {
    "winter": "Dec 2019 - Feb 2020",
    "spring": "Mar - May 2020",
    "summer": "Jun - Aug 2020",
    "fall": "Sep - Nov 2020",
}
INTERVALS_DAYS = (6, 12, 18, 24, 36, 48)
TILE_PX = 1200  # 1 degree at 3 arcseconds

WORLDCOVER_CLASSES = {
    10: "tree-cover",
    20: "shrubland",
    30: "grassland",
    40: "cropland",
    50: "built-up",
    60: "bare-sparse",
    70: "snow-ice",
    80: "water",
    90: "herbaceous-wetland",
    95: "mangroves",
    100: "moss-lichen",
}

# Forest-loss histories, defined on 3-arcsecond cells from 30 m Hansen pixels.
# A cell counts only when one history dominates it, so a mixed cell never
# lends its coherence to a class it barely belongs to.
MIN_TREECOVER_FOREST = 70.0  # % canopy in 2000, cell mean
MIN_LOSS_FRACTION = 0.5  # share of the cell's 30 m pixels lost in the window
LOSS_HISTORIES = {
    # Forest through the coherence year; cleared 2022-2023. The control: the
    # same kind of place as a 2020 clearing, before anyone cut it.
    "forest-cut-later": (22, 23),
    "cut-during-2020": (20, 20),
    # Cleared 2016-2018, so already open ground during the coherence year.
    "cut-2016-2018": (16, 18),
}


def _hemi(value: int, pos: str, neg: str, width: int) -> str:
    return f"{pos if value >= 0 else neg}{abs(value):0{width}d}"


def gssic_tile(lat_top: int, lon_left: int) -> str:
    """Coherence tiles are named by their upper-left corner: S07W056 spans -7..-8, -56..-55."""
    return _hemi(lat_top, "N", "S", 2) + _hemi(lon_left, "E", "W", 3)


def worldcover_tile(lat: float, lon: float) -> str:
    """WorldCover 3-degree tiles are named by their lower-left corner."""
    lat0 = int(math.floor(lat / 3.0) * 3)
    lon0 = int(math.floor(lon / 3.0) * 3)
    return _hemi(lat0, "N", "S", 2) + _hemi(lon0, "E", "W", 3)


def hansen_tile(lat: float, lon: float) -> str:
    """Hansen 10-degree tiles are named by their upper-left corner: 00N_060W."""
    lat0 = int(math.ceil(lat / 10.0) * 10)
    lon0 = int(math.floor(lon / 10.0) * 10)
    lat_part = f"{abs(lat0):02d}{'N' if lat0 >= 0 else 'S'}"
    lon_part = f"{abs(lon0):03d}{'E' if lon0 >= 0 else 'W'}"
    return f"{lat_part}_{lon_part}"


@dataclass(frozen=True)
class Site:
    name: str
    lat_top: int
    lon_left: int
    biome: str
    benchmark: str | None = None

    @property
    def bounds(self) -> tuple[float, float, float, float]:
        """(west, south, east, north) of the 1-degree coherence tile."""
        return (self.lon_left, self.lat_top - 1, self.lon_left + 1, self.lat_top)

    @property
    def transform(self) -> Affine:
        step = 1.0 / TILE_PX
        return Affine(step, 0.0, self.lon_left, 0.0, -step, self.lat_top)


def _vsicurl(url: str) -> str:
    return f"/vsicurl/{url}"


def coherence_url(site: Site, season: str, layer: str, pol: str = "vv") -> str:
    tile = gssic_tile(site.lat_top, site.lon_left)
    return f"{GSSIC_BASE}/{tile}/{tile}_{season}_{pol}_{layer}.tif"


# GDAL's own HTTP retries, used for every remote raster read. A failed
# /vsicurl/ lookup is cached by GDAL for the life of the process, so a Python
# loop around rasterio.open would only replay the cached failure.
def gdal_retry_env() -> Any:
    """A rasterio environment with GDAL's HTTP retries on (3 tries, 2 s apart)."""
    return rasterio.Env(GDAL_HTTP_MAX_RETRY="3", GDAL_HTTP_RETRY_DELAY="2")


def _is_absent(url: str) -> bool:
    """Whether the archive answers 404 for ``url``: asked directly, not read off an error.

    GDAL reports a timeout, a reset or a 5xx on open with the same "does not
    exist" wording as a real 404, so the open error cannot tell them apart.
    """
    import requests

    try:
        return requests.head(url, timeout=60, allow_redirects=True).status_code == 404
    except requests.RequestException:
        return False


def _read_or_none(url: str) -> np.ndarray | None:
    """Band 1 as float, None only when the archive has no such file.

    Reading a network failure as "no data" would drop a whole site from every
    study without a word, so a failed open that is not a 404 is raised.
    """
    try:
        with gdal_retry_env(), rasterio.open(_vsicurl(url)) as src:
            return src.read(1).astype(np.float64)
    except RasterioIOError:
        if _is_absent(url):
            return None
        raise


def share(selection: np.ndarray) -> float | None:
    """Mean of a boolean selection to 4 places; None (JSON null, not NaN) when it is empty."""
    return round(float(selection.mean()), 4) if selection.size else None


def read_gssic(site: Site, season: str, layer: str, pol: str = "vv") -> np.ndarray | None:
    """One layer as float on the site grid; None if the archive has no such layer.

    Coherence comes back as 0-1 and tau in days. ``AMP`` (seasonal mean
    backscatter, terrain-flattened gamma0) comes back in dB, using the data
    set's encoding ``DN = 10 ** ((dB + 83) / 20)`` (Kellndorfer et al. 2022,
    table 3).
    """
    dn = _read_or_none(coherence_url(site, season, layer, pol))
    if dn is None:
        return None
    if dn.shape != (TILE_PX, TILE_PX):
        raise ValueError(f"unexpected tile shape {dn.shape} for {site.name}")
    if layer == "AMP":
        with np.errstate(divide="ignore"):
            out = 20.0 * np.log10(dn) - 83.0
    else:
        out = dn / (100.0 if layer.startswith("COH") else 1000.0)
    out[dn == 0] = np.nan
    return out


def _resample_to_site(
    url: str,
    site: Site,
    resampling: Resampling,
    *,
    transform_values: Any = None,
) -> np.ndarray:
    """Read the window under the site from a finer grid and aggregate onto the site grid."""
    west, south, east, north = site.bounds
    with rasterio.open(_vsicurl(url)) as src:
        window = (
            from_bounds(west, south, east, north, transform=src.transform)
            .round_offsets()
            .round_lengths()
        )
        data = src.read(1, window=window)
        src_transform = src.window_transform(window)
        crs = src.crs
    values = transform_values(data) if transform_values is not None else data.astype(np.float32)
    out = np.full((TILE_PX, TILE_PX), np.nan, dtype=np.float32)
    reproject(
        values,
        out,
        src_transform=src_transform,
        src_crs=crs,
        dst_transform=site.transform,
        dst_crs=crs,
        resampling=resampling,
        src_nodata=np.nan,
        dst_nodata=np.nan,
    )
    return out


def worldcover_url(tile: str, year: int = 2020) -> str:
    """URL of one 3-degree WorldCover map tile for ``year`` (2020 v100 or 2021 v200)."""
    version = WORLDCOVER_VERSIONS[year]
    return (
        f"{WORLDCOVER_ROOT}/{version}/{year}/map/ESA_WorldCover_10m_{year}_{version}_{tile}_Map.tif"
    )


def read_worldcover(site: Site, year: int = 2020) -> np.ndarray:
    """Majority WorldCover class per coherence cell (uint8 codes; 0 where missing).

    The 2021 map (v200) was made with an improved algorithm, so ESA warns
    that differences from 2020 (v100) mix real change with method change.
    """
    west, south, east, north = site.bounds
    tile = worldcover_tile(south + 0.5, west + 0.5)
    if worldcover_tile(north - 1e-6, east - 1e-6) != tile:
        raise ValueError(f"{site.name} straddles two WorldCover tiles; pick a site inside one")
    url = worldcover_url(tile, year)
    with rasterio.open(_vsicurl(url)) as src:
        window = from_bounds(west, south, east, north, transform=src.transform)
        window = window.round_offsets().round_lengths()
        classes = src.read(1, window=window)
    return block_mode(classes, TILE_PX)


def block_mode(classes: np.ndarray, size: int) -> np.ndarray:
    """Majority class in each block of a fine class map, as a size x size map.

    Read at full resolution and counted here, so the vote uses every 10 m
    pixel instead of whatever an overview level happened to keep.
    """
    rows, cols = classes.shape
    fy, fx = rows // size, cols // size
    if fy == 0 or fx == 0:
        raise ValueError(f"class map {classes.shape} is coarser than {size} x {size}")
    blocks = classes[: fy * size, : fx * size].reshape(size, fy, size, fx)
    codes = [0, *WORLDCOVER_CLASSES]
    counts = np.stack([(blocks == c).sum(axis=(1, 3)) for c in codes])
    return np.asarray(codes, dtype=np.uint8)[counts.argmax(axis=0)]


def read_hansen(site: Site) -> dict[str, np.ndarray]:
    """Cell-mean 2000 tree cover and the share of each loss history per coherence cell."""
    west, south, east, north = site.bounds
    tile = hansen_tile(north - 1e-6, west + 1e-6)
    if hansen_tile(south + 1e-6, east - 1e-6) != tile:
        raise ValueError(f"{site.name} straddles two Hansen tiles; pick a site inside one")
    base = f"{HANSEN_BASE}/Hansen_GFC-2023-v1.11"
    treecover = _resample_to_site(f"{base}_treecover2000_{tile}.tif", site, Resampling.average)
    out = {"treecover2000": treecover}

    def share(lo: int, hi: int):
        return lambda year: ((year >= lo) & (year <= hi)).astype(np.float32)

    url = f"{base}_lossyear_{tile}.tif"
    out["loss-any"] = _resample_to_site(
        url, site, Resampling.average, transform_values=share(1, 23)
    )
    for name, (lo, hi) in LOSS_HISTORIES.items():
        out[name] = _resample_to_site(url, site, Resampling.average, transform_values=share(lo, hi))
    return out


def loss_history_masks(hansen: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
    """Boolean cell masks for stable forest and each dominant loss history."""
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", category=RuntimeWarning)
        forest_2000 = hansen["treecover2000"] >= MIN_TREECOVER_FOREST
        masks = {"stable-forest": forest_2000 & (hansen["loss-any"] == 0)}
        for name in LOSS_HISTORIES:
            dominant = hansen[name] >= MIN_LOSS_FRACTION
            # Only that history: no other loss year touches more than a sliver.
            others = (hansen["loss-any"] - hansen[name]) <= 0.1
            masks[name] = forest_2000 & dominant & others
    return masks


SHARE_ABOVE = (0.1, 0.2, 0.3)


def summarize(values: np.ndarray, mask: np.ndarray, *, shares: bool = False) -> dict[str, Any]:
    """Quartiles and mean of the masked values.

    Coherence is stored in steps of 0.01, so medians move in whole steps;
    the mean and the share of cells above fixed levels show smaller shifts.
    """
    sample = values[mask & np.isfinite(values)]
    if sample.size == 0:
        return {"n": 0}
    p25, p50, p75 = np.percentile(sample, [25, 50, 75])
    out: dict[str, Any] = {
        "n": int(sample.size),
        "mean": round(float(sample.mean()), 4),
        "p25": round(float(p25), 4),
        "median": round(float(p50), 4),
        "p75": round(float(p75), 4),
    }
    if shares:
        out["share_above"] = {f"{t:.1f}": round(float((sample > t).mean()), 4) for t in SHARE_ABOVE}
    return out


def fit_decay(intervals: Sequence[float], medians: Sequence[float]) -> dict[str, Any]:
    """Fit gamma(t) = (1 - rho) * exp(-t / tau) + rho to class medians.

    The same model the data set fits per pixel, fitted here to the class
    median curve so the class value can be checked against the median of the
    data set's own per-pixel parameters. Bounded: 0 <= rho <= 1, 0.1 <= tau.
    """
    from scipy.optimize import curve_fit

    t = np.asarray(intervals, dtype=float)
    g = np.asarray(medians, dtype=float)
    ok = np.isfinite(g)
    if ok.sum() < 3:
        return {"status": "too-few-intervals"}

    def model(t, rho, tau):
        return (1.0 - rho) * np.exp(-t / tau) + rho

    try:
        (rho, tau), cov = curve_fit(
            model, t[ok], g[ok], p0=(float(np.nanmin(g)), 10.0), bounds=((0.0, 0.1), (1.0, 1e4))
        )
    except RuntimeError:
        return {"status": "no-convergence"}
    resid = g[ok] - model(t[ok], rho, tau)
    err = np.sqrt(np.diag(cov)) if np.all(np.isfinite(cov)) else [float("nan")] * 2
    return {
        "status": "ok",
        "rho_inf": round(float(rho), 4),
        "tau_days": round(float(tau), 3),
        "rho_inf_se": round(float(err[0]), 4),
        "tau_days_se": round(float(err[1]), 3),
        "rmse": round(float(np.sqrt(np.mean(resid**2))), 4),
        "coherence_12d": round(float(model(12.0, rho, tau)), 4),
    }


def analyze_site(site: Site, *, pol: str = "vv") -> dict[str, Any]:
    """Every statistic for one site, from the three products."""
    worldcover = read_worldcover(site)
    hansen = read_hansen(site)
    groups: dict[str, dict[str, np.ndarray]] = {
        "land-cover": {
            name: worldcover == code
            for code, name in WORLDCOVER_CLASSES.items()
            if (worldcover == code).sum() >= 500
        },
        "loss-history": loss_history_masks(hansen),
    }
    result: dict[str, Any] = {
        "site": site.name,
        "biome": site.biome,
        "benchmark": site.benchmark,
        "tile": gssic_tile(site.lat_top, site.lon_left),
        "bounds": site.bounds,
        "polarization": pol,
        "band": "C (Sentinel-1)",
        "groups": {},
    }
    for season in SEASONS:
        layers = {
            f"COH{d:02d}": read_gssic(site, season, f"COH{d:02d}", pol) for d in INTERVALS_DAYS
        }
        params = {p: read_gssic(site, season, p, pol) for p in ("rho", "tau", "rmse")}
        for group, masks in groups.items():
            for name, mask in masks.items():
                entry = (
                    result["groups"]
                    .setdefault(group, {})
                    .setdefault(name, {"n_cells": int(mask.sum()), "seasons": {}})
                )
                curve = {}
                for d in INTERVALS_DAYS:
                    layer = layers[f"COH{d:02d}"]
                    curve[str(d)] = (
                        summarize(layer, mask, shares=True) if layer is not None else {"n": 0}
                    )
                medians = [curve[str(d)].get("median", float("nan")) for d in INTERVALS_DAYS]
                entry["seasons"][season] = {
                    "coherence": curve,
                    "class_fit": fit_decay(list(INTERVALS_DAYS), medians),
                    "pixel_fit": {
                        p: summarize(v, mask) if v is not None else {"n": 0}
                        for p, v in params.items()
                    },
                }
    return result


CLEARING = "cut-during-2020"
CONTROL = "forest-cut-later"


def clearing_contrast(result: dict[str, Any]) -> dict[str, Any]:
    """Coherence of 2020 clearings minus the same kind of forest cut later, per season and interval.

    Both classes were closed forest in 2000 and both were cleared, so the
    contrast isolates the year of the clearing, not where clearings happen.
    A positive mean difference means clearing raised coherence.
    """
    history = result["groups"].get("loss-history", {})
    if CLEARING not in history or CONTROL not in history:
        return {"status": "missing-class"}
    out: dict[str, Any] = {"cleared": CLEARING, "control": CONTROL, "seasons": {}}
    for season in SEASONS:
        cut = history[CLEARING]["seasons"][season]["coherence"]
        ctl = history[CONTROL]["seasons"][season]["coherence"]
        rows = {}
        for d in INTERVALS_DAYS:
            a, b = cut[str(d)], ctl[str(d)]
            if a.get("n", 0) < 200 or b.get("n", 0) < 200:
                continue
            rows[str(d)] = {
                "mean_cleared": a["mean"],
                "mean_control": b["mean"],
                "mean_difference": round(a["mean"] - b["mean"], 4),
                "share_above_0.2_cleared": a["share_above"]["0.2"],
                "share_above_0.2_control": b["share_above"]["0.2"],
            }
        out["seasons"][season] = rows
    return out


STABLE = "stable-forest"
DETECTION_INTERVAL_DAYS = 12  # NISAR's repeat cycle
BASELINE_SEASON = "winter"  # Dec 2019 to Feb 2020: before most 2020 clearings
FALSE_ALARM_RATES = (0.01, 0.001)
MIN_DETECTION_CELLS = 200


def roc_summary(
    positives: np.ndarray,
    negatives: np.ndarray,
    *,
    false_alarm_rates: Sequence[float] = FALSE_ALARM_RATES,
) -> dict[str, Any]:
    """How well a score separates positives from negatives; a higher score means "flag".

    ``auc`` is the probability that a random positive outscores a random
    negative (ties count half). For each target false-alarm rate, the
    threshold is set on the negatives by ``thresholds.calibrate``: cells
    above it are flagged, and cells tied at it in the share that makes the
    negatives' rate exactly the target. Scores here are quantised to 0.01,
    so flagging no tied cells would run well under the target (a fifth of it
    in places) and understate recall. The rate is computed, not assumed.
    """
    pos = positives[np.isfinite(positives)]
    neg = negatives[np.isfinite(negatives)]
    out: dict[str, Any] = {"n_positive": int(pos.size), "n_negative": int(neg.size)}
    if pos.size < MIN_DETECTION_CELLS or neg.size < MIN_DETECTION_CELLS:
        out["status"] = "too-few-cells"
        return out
    ranks = rankdata(np.concatenate([pos, neg]))
    auc = (ranks[: pos.size].sum() - pos.size * (pos.size + 1) / 2) / (pos.size * neg.size)
    out["auc"] = round(float(auc), 4)
    out["operating_points"] = []
    for rate in false_alarm_rates:
        threshold, tie_share = calibrate(neg, rate)
        out["operating_points"].append(
            {
                "target_false_alarm_rate": rate,
                "threshold": round(threshold, 4),
                "false_alarm_rate": round(flagged_share(neg, threshold, tie_share), 5),
                "recall": round(flagged_share(pos, threshold, tie_share), 4),
            }
        )
    return out


def detection_scores(
    coherence: dict[str, np.ndarray | None], masks: dict[str, np.ndarray]
) -> dict[str, Any]:
    """Real separability of 2020 clearings from forest, on one interval's seasonal coherence.

    ``coherence`` maps season to a coherence layer. Two gain scores per season:

    - ``level``: the season's coherence, as a detector with one fixed forest
      threshold would see it;
    - ``change``: the season's coherence minus the same cell's coherence in
      the baseline season, as a detector that compares each cell with its own
      history would see it.

    Positives are cells cleared during 2020. Negatives are stable forest
    (the false-alarm population an operator would face) and, separately, the
    control of forest cleared in 2022-23 (same kind of place, still standing).
    """
    baseline = coherence.get(BASELINE_SEASON)
    out: dict[str, Any] = {
        "interval_days": DETECTION_INTERVAL_DAYS,
        "baseline_season": BASELINE_SEASON,
        "positive": CLEARING,
        "seasons": {},
    }
    if CLEARING not in masks:
        out["status"] = "missing-class"
        return out
    for season, layer in coherence.items():
        if season == BASELINE_SEASON or layer is None:
            continue
        scores = {"level": layer}
        if baseline is not None:
            scores["change"] = layer - baseline
        rows: dict[str, Any] = {}
        for score_name, score in scores.items():
            rows[score_name] = {
                negative: roc_summary(score[masks[CLEARING]], score[masks[negative]])
                for negative in (STABLE, CONTROL)
                if negative in masks
            }
        out["seasons"][season] = rows
    return out


LOSS_SHARE_BINS = ((0.05, 0.15), (0.15, 0.3), (0.3, 0.5), (0.5, 0.75), (0.75, 1.0))
METRES_PER_ARCSEC = 1852.0 / 60.0  # one arcsecond of latitude, ~30.9 m


def cell_area_ha(lat: float) -> float:
    """Area of one 3-arcsecond coherence cell at a latitude, in hectares."""
    side = 3 * METRES_PER_ARCSEC
    return side * side * math.cos(math.radians(lat)) / 10_000


def recall_by_loss_share(
    score: np.ndarray,
    hansen: dict[str, np.ndarray],
    stable: np.ndarray,
    *,
    cell_ha: float,
    false_alarm_rates: Sequence[float] = FALSE_ALARM_RATES,
    bins: Sequence[tuple[float, float]] = LOSS_SHARE_BINS,
) -> dict[str, Any]:
    """Recall on closed-forest cells by the share of the cell cleared in 2020.

    The threshold for each false-alarm rate is set on stable forest, exactly
    as in ``roc_summary``. A cell counts towards a bin when it was closed
    forest in 2000, its 2020 loss share falls in the bin (upper edge
    inclusive for the last bin), and loss in every other year covers no more
    than 10 % of it. The share times the cell's area is the cleared area,
    reported as the bin's median in hectares.
    """
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", category=RuntimeWarning)
        forest = hansen["treecover2000"] >= MIN_TREECOVER_FOREST
        share = hansen[CLEARING]
        only_2020 = (hansen["loss-any"] - share) <= 0.1
    neg = score[stable & np.isfinite(score)]
    out: dict[str, Any] = {"cell_ha": round(cell_ha, 3), "operating_points": []}
    if neg.size < MIN_DETECTION_CELLS:
        out["status"] = "too-few-cells"
        return out
    for rate in false_alarm_rates:
        threshold, tie_share = calibrate(neg, rate)
        rows = []
        for i, (lo, hi) in enumerate(bins):
            upper = share <= hi if i == len(bins) - 1 else share < hi
            cells = forest & only_2020 & (share >= lo) & upper & np.isfinite(score)
            n = int(cells.sum())
            row: dict[str, Any] = {"loss_share": [lo, hi], "n": n}
            if n >= MIN_DETECTION_CELLS:
                row["recall"] = round(flagged_share(score[cells], threshold, tie_share), 4)
                row["median_cleared_ha"] = round(float(np.median(share[cells])) * cell_ha, 3)
            rows.append(row)
        out["operating_points"].append(
            {
                "target_false_alarm_rate": rate,
                "threshold": round(threshold, 4),
                "false_alarm_rate": round(flagged_share(neg, threshold, tie_share), 5),
                "bins": rows,
            }
        )
    return out


def site_detection(site: Site, *, pol: str = "vv") -> dict[str, Any]:
    """Read one site's 12-day seasonal coherence and score the 2020 clearings."""
    hansen = read_hansen(site)
    masks = loss_history_masks(hansen)
    coherence = {
        season: read_gssic(site, season, f"COH{DETECTION_INTERVAL_DAYS:02d}", pol)
        for season in SEASONS
    }
    out = detection_scores(coherence, masks)
    cell_ha = cell_area_ha(site.lat_top - 0.5)
    out["by_loss_share"] = {
        season: recall_by_loss_share(layer, hansen, masks[STABLE], cell_ha=cell_ha)
        for season, layer in coherence.items()
        if season != BASELINE_SEASON and layer is not None
    }
    return out


SITES = {
    "amazon-para": Site(
        "amazon-para", -7, -56, "tropical moist forest, Para, Brazil", "amazon-para"
    ),
    "oregon-coast-range": Site(
        "oregon-coast-range", 46, -124, "temperate conifer plantation forest, Oregon, USA"
    ),
    "eastern-woodland": Site(
        "eastern-woodland", 38, -79, "temperate broadleaf forest, Virginia, USA", "eastern-woodland"
    ),
    "sierra-madre": Site(
        "sierra-madre",
        27,
        -108,
        "pine-oak montane forest, Chihuahua/Sinaloa, Mexico",
        "sierra-madre-t99",
    ),
    "sumatra-riau": Site(
        "sumatra-riau", 1, 101, "tropical lowland forest and plantations, Riau, Indonesia"
    ),
    "central-kalimantan": Site(
        "central-kalimantan", -1, 113, "tropical lowland and peat forest, Kalimantan, Indonesia"
    ),
    "congo-basin": Site(
        "congo-basin", 1, 23, "tropical moist forest, Tshopo, Democratic Republic of the Congo"
    ),
    "bolivia-chiquitania": Site(
        "bolivia-chiquitania", -16, -62, "tropical dry forest, Chiquitania, Bolivia"
    ),
    "alberta-boreal": Site("alberta-boreal", 55, -116, "boreal mixedwood forest, Alberta, Canada"),
    "sweden-boreal": Site(
        "sweden-boreal", 61, 15, "boreal managed conifer forest, Dalarna, Sweden"
    ),
    "georgia-pine": Site(
        "georgia-pine", 32, -83, "southern pine plantation and mixed forest, Georgia, USA"
    ),
    "honduras-moskitia": Site(
        "honduras-moskitia", 16, -86, "tropical moist forest and reserves, Mosquitia, Honduras"
    ),
    "guatemala-peten": Site(
        "guatemala-peten", 18, -91, "tropical moist forest and reserves, Peten, Guatemala"
    ),
}


def main(argv: list[str] | None = None) -> int:
    """Measure real C-band coherence by land cover and forest-loss history for named sites."""
    import argparse

    parser = argparse.ArgumentParser(prog="understory-public-coherence", description=main.__doc__)
    parser.add_argument(
        "sites", nargs="*", metavar="SITE", help=f"any of {', '.join(SITES)}; default all"
    )
    parser.add_argument("--out-dir", type=Path, default=Path("results/public-coherence"))
    args = parser.parse_args(argv)
    unknown = [n for n in args.sites if n not in SITES]
    if unknown:
        parser.error(f"unknown site(s): {', '.join(unknown)}")
    for name in args.sites or list(SITES):
        site = SITES[name]
        result = analyze_site(site)
        result["clearing_contrast"] = clearing_contrast(result)
        result["detection"] = site_detection(site)
        from understory_core.public_fusion import site_fusion

        result["backscatter_fusion"] = site_fusion(site)
        result["sources"] = SOURCES
        write_result(result, args.out_dir / f"{name}.json")
        print(f"wrote {args.out_dir / f'{name}.json'}")
    return 0


SOURCES = {
    "coherence": {
        "name": "Global Seasonal Sentinel-1 Interferometric Coherence and Backscatter",
        "citation": "Kellndorfer et al. 2022, Scientific Data 9:73, doi:10.1038/s41597-022-01189-6",
        "license": "CC BY 4.0",
        "url": GSSIC_BASE,
    },
    "land_cover": {
        "name": "ESA WorldCover 2020 v100",
        "citation": "Zanaga et al. 2021, doi:10.5281/zenodo.5571936",
        "license": "CC BY 4.0",
        "url": WORLDCOVER_BASE,
    },
    "forest_loss": {
        "name": "Global Forest Change 2000-2023 v1.11",
        "citation": "Hansen et al. 2013, Science 342:850, doi:10.1126/science.1244693",
        "license": "CC BY 4.0",
        "url": HANSEN_BASE,
    },
}


def write_result(result: dict[str, Any], out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2) + "\n")
