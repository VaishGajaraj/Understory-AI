"""NISAR GUNW discovery via the ASF DAAC.

First contact with the archive (July 2026) established the real product model,
which this module encodes:

- One L2 GUNW granule IS one interferometric pair — reference and secondary
  acquisition windows are encoded in the scene name. Pairing happens upstream
  at the NISAR SDS; discovery parses it, it does not construct it.
- Products exist in three maturity tiers: BETA (pre-calibration), PROVISIONAL
  (calibrated and partially validated, available from June 2026 acquisitions),
  and validated V1 (expected with the Q4 2026 reprocessing campaign). Final
  benchmark results are re-run on validated V1.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

from understory_core.aoi import AreaOfInterest

logger = logging.getLogger(__name__)

# NISAR repeat cycle in days — a hard floor on detection latency.
REPEAT_CYCLE_DAYS = 12

# CMR collection short names per calibration tier.
GUNW_COLLECTIONS = {
    "beta": "NISAR_L2_GUNW_BETA_V1",
    "provisional": "NISAR_L2_GUNW_PROVISIONAL_V1",
    "validated": "NISAR_L2_GUNW_V1",
}

# The default tier for every code path. Provisional is the first tier fit for
# any real measurement; beta is pre-calibration and kept only for archaeology.
DEFAULT_TIER = "provisional"

# Provisional production starts at acquisitions from this date forward. Earlier
# acquisitions exist only as BETA, so a provisional search window that opens
# before this date is not "no coverage" — it is a window asking for products
# that were never produced. This cost a benchmark AOI its whole first pass:
# amazon-para read as zero granules on the beta default while the provisional
# collection held seven.
PROVISIONAL_EPOCH = date(2026, 6, 17)

_TIMESTAMP = re.compile(r"\d{8}T\d{6}")


@dataclass(frozen=True)
class GunwPair:
    """One NISAR L2 GUNW granule: a geocoded interferometric pair."""

    granule_id: str
    track: int  # ASF pathNumber
    frame: int
    flight_direction: str  # "ASCENDING" | "DESCENDING"
    reference_start: datetime
    secondary_start: datetime
    url: str  # HTTPS distribution URL
    s3_url: str | None
    calibration_tier: str  # "beta" | "provisional" | "validated"
    # Catalog-reported size and checksum, when CMR carries them. Both feed the
    # integrity check in ingest; both are optional because their presence for
    # NISAR GUNW is not guaranteed (see pair_from_asf_properties).
    size_bytes: int | None = None
    md5: str | None = None

    @property
    def temporal_baseline_days(self) -> int:
        """Temporal baseline in whole days, rounded from seconds.

        Learned from the live archive: the 12-day repeat is exact to minutes,
        not to timestamps — a secondary pass starting minutes earlier in the
        day crosses a date boundary and timedelta.days truncates to 11, which
        silently discarded roughly half the usable pairs. Round, never
        truncate.
        """
        delta = self.secondary_start - self.reference_start
        return round(delta.total_seconds() / 86_400)

    @property
    def frame_key(self) -> tuple[int, int, str]:
        return (self.track, self.frame, self.flight_direction)

    @property
    def midpoint(self) -> datetime:
        return self.reference_start + (self.secondary_start - self.reference_start) / 2


def parse_pair_times(scene_name: str) -> tuple[datetime, datetime]:
    """Reference and secondary acquisition start times from a GUNW scene name.

    Names carry four timestamps: reference start/end, secondary start/end, e.g.
    NISAR_L2_PR_GUNW_009_155_D_094_010_2000_SH_20260107T231703_20260107T231737_
    20260119T231703_20260119T231738_X05010_N_P_J_001
    """
    stamps = _TIMESTAMP.findall(scene_name)
    if len(stamps) < 4:
        raise ValueError(
            f"expected 4 timestamps in GUNW scene name, got {len(stamps)}: {scene_name}"
        )
    fmt = "%Y%m%dT%H%M%S"
    return datetime.strptime(stamps[0], fmt), datetime.strptime(stamps[2], fmt)


def pair_from_asf_properties(properties: dict, tier: str) -> GunwPair:
    """Build a GunwPair from an asf_search result's ``properties`` dict."""
    scene = properties["sceneName"]
    reference_start, secondary_start = parse_pair_times(scene)
    s3_urls = [u for u in properties.get("s3Urls") or [] if u.endswith(".h5")]
    return GunwPair(
        granule_id=scene,
        track=int(properties["pathNumber"]),
        frame=int(properties["frameNumber"]),
        flight_direction=str(properties.get("flightDirection", "")).upper(),
        reference_start=reference_start,
        secondary_start=secondary_start,
        url=properties.get("url", ""),
        s3_url=s3_urls[0] if s3_urls else None,
        calibration_tier=tier,
        size_bytes=_h5_size_bytes(properties),
        md5=_md5sum(properties),
    )


def _h5_size_bytes(properties: dict) -> int | None:
    """Bytes of the granule's HDF5 file from the CMR record, if reported.

    asf_search's NISARProduct exposes ``bytes`` as ``{filename: {'bytes': int,
    ...}}`` (one entry per distributed file); the generic path leaves it an int.
    Both are tolerated, and anything unexpected yields None rather than raising —
    a missing size just means the length check falls back to Content-Length.
    """
    raw = properties.get("bytes")
    if isinstance(raw, int):
        return raw
    if isinstance(raw, dict):
        # Only the HDF5's own size will do: a browse PNG's or an XML's size
        # would fail a correct download's length check, so no fallback.
        h5 = [v for name, v in raw.items() if name.endswith(".h5")]
        entry = h5[0] if h5 else None
        if isinstance(entry, dict) and isinstance(entry.get("bytes"), int):
            return entry["bytes"]
    return None


def _md5sum(properties: dict) -> str | None:
    """The catalog MD5 for the granule's HDF5, when the record carries one.

    Settled against the live archive (2026-07-27): CMR **does** publish an MD5
    per distributed file for NISAR GUNW, in each ``ArchiveAndDistributionInfo``
    entry's ``Checksum``. asf_search's flat ``md5sum`` property is nonetheless
    ``None`` for these granules — it is not wired to that field — so reading
    only ``md5sum`` silently gives up a digest the archive actually publishes,
    and every download degrades to the honest-but-weaker "fingerprint, not
    verification" path.

    So both are tried: the flat property first, then the per-file checksum from
    the UMM record under whichever key asf_search surfaced it. Anything
    unexpected yields None rather than raising — a missing digest is a weaker
    guarantee, not an error.
    """
    value = properties.get("md5sum")
    if isinstance(value, str) and value:
        return value

    for key in ("archiveAndDistributionInformation", "ArchiveAndDistributionInformation"):
        entries = properties.get(key)
        if not isinstance(entries, list):
            continue
        for entry in entries:
            if not isinstance(entry, dict) or not str(entry.get("Name", "")).endswith(".h5"):
                continue
            checksum = entry.get("Checksum")
            if isinstance(checksum, dict) and str(checksum.get("Algorithm", "")).upper() == "MD5":
                digest = checksum.get("Value")
                if isinstance(digest, str) and digest:
                    return digest
    return None


def check_tier_window(tier: str, start: date, end: date) -> None:
    """Warn when a search window cannot return what the tier can produce.

    An empty result set has two very different causes — the archive has no
    coverage, or the query asked the wrong collection for the wrong epoch — and
    they are indistinguishable downstream. Naming the second one at search time
    is the difference between "no data over this AOI" and a lost afternoon.
    """
    if tier == "provisional" and start < PROVISIONAL_EPOCH:
        logger.warning(
            "provisional window opens %s, before the %s provisional epoch — "
            "acquisitions earlier than that exist only as BETA, so results "
            "will start at the epoch regardless of the window",
            start,
            PROVISIONAL_EPOCH,
        )
    if tier == "beta" and end >= PROVISIONAL_EPOCH:
        logger.warning(
            "searching the BETA collection for a window ending %s — beta is "
            "pre-calibration and stops at the %s epoch; pass tier='provisional' "
            "for anything that will be measured",
            end,
            PROVISIONAL_EPOCH,
        )


def search_gunw_pairs(
    aoi: AreaOfInterest,
    start: date,
    end: date,
    tier: str = DEFAULT_TIER,
    max_results: int | None = None,
) -> list[GunwPair]:
    """Search ASF for GUNW pairs intersecting the AOI in the date window.

    Searching needs no credentials; retrieval does (see docs/DATA_ACCESS.md).
    """
    import asf_search as asf

    if tier not in GUNW_COLLECTIONS:
        raise KeyError(f"unknown calibration tier '{tier}' (known: {sorted(GUNW_COLLECTIONS)})")
    check_tier_window(tier, start, end)
    # asf_search.search is a function shadowing a submodule of the same name,
    # which the type checker resolves to the module; getattr sidesteps that.
    search_fn = getattr(asf, "search")  # noqa: B009

    def run_search():
        found = search_fn(
            shortName=GUNW_COLLECTIONS[tier],
            intersectsWith=aoi.wkt,
            start=start.isoformat(),
            # A bare date parses as that day's midnight, which would leave out
            # every granule acquired on the end date itself.
            end=f"{_as_date(end).isoformat()}T23:59:59Z",
            maxResults=max_results,
        )
        # asf_search logs a failed CMR page and returns what it has; a short
        # list would then read as gaps in the frame. Raise so it is retried.
        found.raise_if_incomplete()
        return found

    results = _with_retry(run_search)
    pairs = [pair_from_asf_properties(r.properties, tier) for r in results]
    if not pairs:
        logger.warning(
            "no %s GUNW granules intersect AOI '%s' in %s..%s — before concluding "
            "the archive is empty here, confirm the tier: the same AOI can hold "
            "zero beta granules and a usable provisional series",
            tier,
            aoi.name,
            start,
            end,
        )
    return sorted(pairs, key=lambda p: (p.frame_key, p.reference_start))


def _as_date(value: date) -> date:
    """A datetime is a date too; keep only its calendar day for the bound."""
    return value.date() if isinstance(value, datetime) else value


def _with_retry(op, attempts: int = 3, base_delay_s: float = 2.0):
    """Retry a CMR/ASF call on transient failures with exponential backoff.

    Cron watches and long benchmark runs should not die on one blip of the
    search API. Only network/server-shaped errors retry; programming errors
    (bad parameters, unknown tier) surface immediately.
    """
    import time

    import asf_search as asf
    import requests

    transient = (
        asf.exceptions.ASFSearchError,
        asf.exceptions.CMRIncompleteError,
        requests.RequestException,
        ConnectionError,
    )
    for attempt in range(attempts):
        try:
            return op()
        except asf.exceptions.ASFSearch4xxError:
            # A 4xx is a bad request, not a blip: the same call fails again.
            raise
        except transient as e:
            if attempt == attempts - 1:
                raise
            delay = base_delay_s * (2**attempt)
            logger.warning(
                "search attempt %d/%d failed (%s) — retrying in %.0fs",
                attempt + 1,
                attempts,
                type(e).__name__,
                delay,
            )
            time.sleep(delay)
    raise AssertionError("unreachable")


def group_by_frame(pairs: list[GunwPair]) -> dict[tuple[int, int, str], list[GunwPair]]:
    """Group pairs by (track, frame, direction), time-ordered within each frame.

    A coherence stack is built per frame group; mixing geometries corrupts the
    per-pixel time series.
    """
    grouped: dict[tuple[int, int, str], list[GunwPair]] = {}
    for pair in sorted(pairs, key=lambda p: p.reference_start):
        grouped.setdefault(pair.frame_key, []).append(pair)
    return grouped


def single_cycle_pairs(pairs: list[GunwPair]) -> list[GunwPair]:
    """Keep only pairs at exactly one repeat cycle (12 days).

    Longer temporal baselines decorrelate too heavily in forest to be usable
    in the v0 time series.
    """
    return [p for p in pairs if p.temporal_baseline_days == REPEAT_CYCLE_DAYS]


def dedupe_pairs(pairs: list[GunwPair]) -> list[GunwPair]:
    """One granule per (frame, reference, secondary) interferometric pair.

    The archive publishes the same pair more than once — full- vs
    partial-frame coverage variants and reprocessed production counters.
    Stacking both would insert duplicate timesteps. Preference: full-frame
    coverage, then the newest processing version, the better orbit and the
    highest production counter (see ``_dedupe_rank``).
    """
    best: dict[tuple, GunwPair] = {}
    for pair in pairs:
        # Date-level key: same-day acquisitions of one frame are one pass
        # (slice timestamps differ by seconds between coverage variants).
        key = (pair.frame_key, pair.reference_start.date(), pair.secondary_start.date())
        incumbent = best.get(key)
        if incumbent is None or _dedupe_rank(pair) > _dedupe_rank(incumbent):
            best[key] = pair
    return sorted(best.values(), key=lambda p: (p.frame_key, p.reference_start))


# The orbit-accuracy code in a scene name, best last: forecast, near-real-time,
# medium and precise orbit.
ORBIT_ACCURACY = "FNMP"


def _dedupe_rank(pair: GunwPair) -> tuple[int, str, int, str, str]:
    """(full coverage, processing version, orbit accuracy, counter, id), read off the name.

    A scene name ends ``..._<CRID>_<accuracy>_<coverage>_<centre>_<counter>``.
    Coverage is ``F`` (full frame) or ``P`` (partial), but accuracy uses the
    same letters, so the fields are taken by position: matching ``_N_F_`` read
    a full frame with any orbit but near-real-time as partial.
    """
    fields = pair.granule_id.split("_")
    if len(fields) < 5:
        return (0, "", -1, "", pair.granule_id)
    crid, accuracy, coverage, _, counter = fields[-5:]
    # The CRID's first letter names the processing environment, not its age.
    return (
        int(coverage == "F"),
        crid[1:],
        ORBIT_ACCURACY.find(accuracy),
        counter,
        pair.granule_id,
    )


def consecutive_runs(pairs: list[GunwPair]) -> list[list[GunwPair]]:
    """Split one frame's pairs into maximal unbroken chains.

    Two 12-day pairs chain when the first's secondary acquisition *is* the
    second's reference acquisition, so the pair sequence walks one continuous
    set of passes: 06-21/07-03, 07-03/07-15, 07-15/07-27 is a chain of three
    spanning four acquisitions.

    This is the distinction between a count and a time series. The rolling
    baseline in ``understory_detect`` is per-pixel along time and assumes
    evenly spaced timesteps; a missed pass leaves a hole that the baseline
    happily averages across, quietly comparing observations 24 days apart with
    a model calibrated on 12. Three pairs with a gap are two chains of one and
    a chain of one, not a three-step series, and only the chain length predicts
    whether a frame can actually be scored.

    Pairs must all belong to one frame — mixing geometries is meaningless here.
    """
    frame_keys = {pair.frame_key for pair in pairs}
    if len(frame_keys) > 1:
        raise ValueError(
            f"consecutive_runs expects one frame, got {len(frame_keys)}: "
            f"{sorted(frame_keys)} — call group_by_frame first"
        )
    runs: list[list[GunwPair]] = []
    for pair in sorted(pairs, key=lambda p: p.reference_start):
        if runs and runs[-1][-1].secondary_start.date() == pair.reference_start.date():
            runs[-1].append(pair)
        else:
            runs.append([pair])
    return runs


def longest_run(pairs: list[GunwPair]) -> list[GunwPair]:
    """The longest unbroken chain in one frame's pairs (earliest wins ties)."""
    runs = consecutive_runs(pairs)
    return max(runs, key=len) if runs else []


def summarize_coverage(pairs: list[GunwPair], tier: str) -> dict[str, Any]:
    """Return a stable, JSON-ready view of usable archive coverage.

    The summary is intentionally independent of terminal formatting so other
    tools can use archive discovery without scraping ``understory inventory``
    output.

    Frames are recommended by longest unbroken chain rather than raw pair
    count, because the chain is what the rolling baseline can consume — see
    ``consecutive_runs``.
    """
    usable = dedupe_pairs(single_cycle_pairs(pairs))
    frames: list[dict[str, Any]] = []
    for (track, frame, direction), frame_pairs in sorted(group_by_frame(usable).items()):
        run = longest_run(frame_pairs)
        frames.append(
            {
                "track": track,
                "frame": frame,
                "direction": direction,
                "pair_count": len(frame_pairs),
                "first_reference": frame_pairs[0].reference_start.date().isoformat(),
                "last_secondary": frame_pairs[-1].secondary_start.date().isoformat(),
                "granule_ids": [pair.granule_id for pair in frame_pairs],
                # The stackable subset: contiguous, so the baseline sees evenly
                # spaced timesteps.
                "longest_run_pairs": len(run),
                "longest_run_first_reference": run[0].reference_start.date().isoformat(),
                "longest_run_last_secondary": run[-1].secondary_start.date().isoformat(),
                "longest_run_granule_ids": [pair.granule_id for pair in run],
                "has_gaps": len(run) < len(frame_pairs),
            }
        )

    recommended = None
    if frames:
        recommended = max(
            frames,
            key=lambda item: (
                item["longest_run_pairs"],
                item["longest_run_last_secondary"],
                -item["track"],
                -item["frame"],
            ),
        )
    return {
        "schema_version": "2",
        "tier": tier,
        "pair_count": len(pairs),
        "single_cycle_pair_count": len(usable),
        "frame_count": len(frames),
        "longest_run_pairs": max((f["longest_run_pairs"] for f in frames), default=0),
        "recommended_frame": recommended,
        "frames": frames,
    }
