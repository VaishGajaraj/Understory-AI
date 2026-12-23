import logging
from datetime import date, datetime

import pytest
from understory_core.discovery import (
    DEFAULT_TIER,
    PROVISIONAL_EPOCH,
    GunwPair,
    check_tier_window,
    consecutive_runs,
    group_by_frame,
    longest_run,
    pair_from_asf_properties,
    parse_pair_times,
    search_gunw_pairs,
    single_cycle_pairs,
    summarize_coverage,
)

# A real scene name from the live BETA archive (first data contact, July 2026).
REAL_SCENE = (
    "NISAR_L2_PR_GUNW_009_155_D_094_010_2000_SH_"
    "20260107T231703_20260107T231737_20260119T231703_20260119T231738_"
    "X05010_N_P_J_001"
)


def make_pair(track: int, frame: int, ref: str, sec: str) -> GunwPair:
    return GunwPair(
        granule_id=f"test-{track}-{frame}-{ref}",
        track=track,
        frame=frame,
        flight_direction="ASCENDING",
        reference_start=datetime.fromisoformat(ref),
        secondary_start=datetime.fromisoformat(sec),
        url="https://example/granule.h5",
        s3_url=None,
        calibration_tier="beta",
    )


def test_parse_pair_times_from_real_scene_name():
    reference, secondary = parse_pair_times(REAL_SCENE)
    assert reference == datetime(2026, 1, 7, 23, 17, 3)
    assert secondary == datetime(2026, 1, 19, 23, 17, 3)
    assert (secondary - reference).days == 12


def test_pair_from_asf_properties():
    properties = {
        "sceneName": REAL_SCENE,
        "pathNumber": 155,
        "frameNumber": 94,
        "flightDirection": "DESCENDING",
        "url": "https://nisar.asf.earthdatacloud.nasa.gov/NISAR/x.h5",
        "s3Urls": [
            "s3://bucket/browse.png",
            "s3://bucket/NISAR_L2_PR_GUNW_....h5",
        ],
    }
    pair = pair_from_asf_properties(properties, tier="beta")
    assert pair.track == 155
    assert pair.frame == 94
    assert pair.temporal_baseline_days == 12
    assert pair.s3_url is not None and pair.s3_url.endswith(".h5")
    assert pair.calibration_tier == "beta"


def test_single_cycle_pairs_drops_long_baselines():
    pairs = [
        make_pair(10, 5, "2026-01-01T09:00", "2026-01-13T09:00"),  # 12 days
        make_pair(10, 5, "2026-01-01T09:00", "2026-01-25T09:00"),  # 24 days
    ]
    kept = single_cycle_pairs(pairs)
    assert len(kept) == 1
    assert kept[0].temporal_baseline_days == 12


def test_group_by_frame_separates_geometries():
    pairs = [
        make_pair(10, 5, "2026-01-13T09:00", "2026-01-25T09:00"),
        make_pair(10, 6, "2026-01-01T09:00", "2026-01-13T09:00"),
        make_pair(10, 5, "2026-01-01T09:00", "2026-01-13T09:00"),
    ]
    grouped = group_by_frame(pairs)
    assert set(grouped) == {(10, 5, "ASCENDING"), (10, 6, "ASCENDING")}
    frame_5 = grouped[(10, 5, "ASCENDING")]
    assert [p.reference_start.day for p in frame_5] == [1, 13]  # time-ordered


def test_coverage_summary_is_json_ready_and_recommends_longest_frame():
    pairs = [
        make_pair(10, 5, "2026-01-01T09:00", "2026-01-13T09:00"),
        make_pair(10, 5, "2026-01-13T09:00", "2026-01-25T09:00"),
        make_pair(11, 8, "2026-01-01T09:00", "2026-01-13T09:00"),
        make_pair(11, 8, "2026-01-01T09:00", "2026-01-25T09:00"),  # not 12-day
    ]
    summary = summarize_coverage(pairs, "provisional")

    assert summary["schema_version"] == "2"
    assert summary["pair_count"] == 4
    assert summary["single_cycle_pair_count"] == 3
    assert summary["recommended_frame"]["track"] == 10
    assert summary["recommended_frame"]["pair_count"] == 2
    assert len(summary["recommended_frame"]["granule_ids"]) == 2


# --- tier defaults ----------------------------------------------------------
#
# The beta default cost amazon-para its first pass: the AOI read as zero
# granules on beta while the provisional collection held seven (verified
# against the live archive 2026-08-05). watch.py already defaulted to
# provisional, so the two entry points disagreed about what "no arguments"
# meant.


def test_default_tier_is_provisional_not_beta():
    assert DEFAULT_TIER == "provisional"
    assert search_gunw_pairs.__defaults__ is not None
    assert DEFAULT_TIER in search_gunw_pairs.__defaults__


def test_provisional_window_before_the_epoch_warns(caplog):
    with caplog.at_level(logging.WARNING, logger="understory_core.discovery"):
        check_tier_window("provisional", date(2025, 7, 1), date(2026, 12, 31))
    assert "provisional epoch" in caplog.text


def test_beta_search_into_the_provisional_era_warns(caplog):
    with caplog.at_level(logging.WARNING, logger="understory_core.discovery"):
        check_tier_window("beta", date(2026, 1, 1), date(2026, 12, 31))
    assert "pre-calibration" in caplog.text


def test_in_window_provisional_search_is_quiet(caplog):
    with caplog.at_level(logging.WARNING, logger="understory_core.discovery"):
        check_tier_window("provisional", PROVISIONAL_EPOCH, date(2026, 12, 31))
    assert caplog.text == ""


# --- contiguity -------------------------------------------------------------
#
# A pair count is not a time series. The rolling baseline is per-pixel along
# time and assumes even spacing, so a stack spanning a missed pass silently
# compares a 24-day observation against a 12-day model.


def test_consecutive_runs_chains_pairs_that_share_an_acquisition():
    """The real Novo Progresso track-103 series: 06-21/07-03, 07-03/07-15,
    07-15/07-27 walks one continuous set of four passes."""
    chain = [
        make_pair(103, 174, "2026-06-21T09:28", "2026-07-03T09:28"),
        make_pair(103, 174, "2026-07-03T09:28", "2026-07-15T09:28"),
        make_pair(103, 174, "2026-07-15T09:28", "2026-07-27T09:28"),
    ]
    runs = consecutive_runs(chain)
    assert len(runs) == 1
    assert len(runs[0]) == 3


def test_a_missed_pass_splits_the_chain():
    pairs = [
        make_pair(103, 174, "2026-06-21T09:28", "2026-07-03T09:28"),
        # 07-03/07-15 never produced: gap.
        make_pair(103, 174, "2026-07-15T09:28", "2026-07-27T09:28"),
        make_pair(103, 174, "2026-07-27T09:28", "2026-08-08T09:28"),
    ]
    runs = consecutive_runs(pairs)
    assert [len(run) for run in runs] == [1, 2]
    assert len(longest_run(pairs)) == 2


def test_consecutive_runs_refuses_mixed_frames():
    with pytest.raises(ValueError, match="one frame"):
        consecutive_runs(
            [
                make_pair(103, 174, "2026-06-21T09:00", "2026-07-03T09:00"),
                make_pair(2, 174, "2026-06-26T09:00", "2026-07-08T09:00"),
            ]
        )


def test_summary_recommends_the_longest_chain_not_the_biggest_pile():
    """Four gapped pairs beat three contiguous ones on raw count and lose on
    the only metric the baseline can use."""
    gapped = [
        make_pair(50, 1, "2026-06-21T09:00", "2026-07-03T09:00"),
        make_pair(50, 1, "2026-07-15T09:00", "2026-07-27T09:00"),
        make_pair(50, 1, "2026-08-08T09:00", "2026-08-20T09:00"),
        make_pair(50, 1, "2026-09-01T09:00", "2026-09-13T09:00"),
    ]
    contiguous = [
        make_pair(103, 174, "2026-06-21T09:00", "2026-07-03T09:00"),
        make_pair(103, 174, "2026-07-03T09:00", "2026-07-15T09:00"),
        make_pair(103, 174, "2026-07-15T09:00", "2026-07-27T09:00"),
    ]
    summary = summarize_coverage(gapped + contiguous, "provisional")

    recommended = summary["recommended_frame"]
    assert recommended["track"] == 103, "must not prefer the frame with more, gappier pairs"
    assert recommended["longest_run_pairs"] == 3
    assert recommended["has_gaps"] is False
    assert summary["longest_run_pairs"] == 3

    gapped_frame = next(f for f in summary["frames"] if f["track"] == 50)
    assert gapped_frame["pair_count"] == 4
    assert gapped_frame["longest_run_pairs"] == 1
    assert gapped_frame["has_gaps"] is True


def test_real_amazon_para_provisional_series_reads_as_one_three_pair_chain():
    """The live archive over amazon-para (Novo Progresso), verified 2026-08-05.

    Nine provisional granules across four frames; track 103 frame 174
    ascending is the only three-pair unbroken chain. Real scene names, so this
    test also covers the parse path end to end — a name-format drift shows up
    here rather than in a benchmark run.
    """
    scenes = [
        # track 103 / frame 174 ascending — the chain
        "NISAR_L2_PR_GUNW_023_103_A_174_024_2000_SH_20260621T092837_20260621T092911_"
        "20260703T092836_20260703T092910_P05023_N_F_J_001",
        "NISAR_L2_PR_GUNW_024_103_A_174_025_2000_SH_20260703T092836_20260703T092910_"
        "20260715T092835_20260715T092910_P05023_N_F_J_001",
        "NISAR_L2_PR_GUNW_025_103_A_174_026_2000_SH_20260715T092835_20260715T092910_"
        "20260727T092835_20260727T092909_P05023_N_F_J_001",
        # track 2 / frame 174 ascending — two pairs
        "NISAR_L2_PR_GUNW_024_002_A_174_025_2000_SH_20260626T092017_20260626T092051_"
        "20260708T092016_20260708T092050_P05023_N_F_J_001",
        "NISAR_L2_PR_GUNW_025_002_A_174_026_2000_SH_20260708T092016_20260708T092050_"
        "20260720T092015_20260720T092050_P05023_N_F_J_001",
        # track 111 / frame 92 descending — two pairs
        "NISAR_L2_PR_GUNW_023_111_D_092_024_2000_SH_20260621T220101_20260621T220135_"
        "20260703T220100_20260703T220135_P05023_N_F_J_001",
        "NISAR_L2_PR_GUNW_024_111_D_092_025_2000_SH_20260703T220100_20260703T220135_"
        "20260715T220100_20260715T220134_P05023_N_F_J_001",
        # track 10 / frame 92 descending — two pairs
        "NISAR_L2_PR_GUNW_024_010_D_092_025_2000_SH_20260626T215241_20260626T215315_"
        "20260708T215240_20260708T215315_P05023_N_F_J_001",
        "NISAR_L2_PR_GUNW_025_010_D_092_026_2000_SH_20260708T215240_20260708T215315_"
        "20260720T215239_20260720T215314_P05023_N_F_J_001",
    ]
    tracks = {"103": 103, "002": 2, "111": 111, "010": 10}
    pairs = []
    for scene in scenes:
        fields = scene.split("_")
        pairs.append(
            pair_from_asf_properties(
                {
                    "sceneName": scene,
                    "pathNumber": tracks[fields[5]],
                    "frameNumber": int(fields[7]),
                    "flightDirection": "ASCENDING" if fields[6] == "A" else "DESCENDING",
                    "url": "https://example.invalid/g.h5",
                },
                "provisional",
            )
        )

    assert all(p.temporal_baseline_days == 12 for p in pairs)
    summary = summarize_coverage(pairs, "provisional")
    assert summary["single_cycle_pair_count"] == 9
    assert summary["frame_count"] == 4
    recommended = summary["recommended_frame"]
    assert (recommended["track"], recommended["frame"], recommended["direction"]) == (
        103,
        174,
        "ASCENDING",
    )
    assert recommended["longest_run_pairs"] == 3
    assert recommended["has_gaps"] is False
    assert recommended["longest_run_first_reference"] == "2026-06-21"
    assert recommended["longest_run_last_secondary"] == "2026-07-27"
    assert all(f["longest_run_pairs"] == 2 for f in summary["frames"] if f["track"] != 103)


def test_summary_run_dates_describe_the_run_not_the_whole_frame():
    pairs = [
        make_pair(7, 7, "2026-06-21T09:00", "2026-07-03T09:00"),
        make_pair(7, 7, "2026-08-08T09:00", "2026-08-20T09:00"),
        make_pair(7, 7, "2026-08-20T09:00", "2026-09-01T09:00"),
    ]
    frame = summarize_coverage(pairs, "provisional")["frames"][0]
    assert frame["first_reference"] == "2026-06-21"
    assert frame["last_secondary"] == "2026-09-01"
    assert frame["longest_run_first_reference"] == "2026-08-08"
    assert frame["longest_run_last_secondary"] == "2026-09-01"
    assert frame["longest_run_granule_ids"] == [p.granule_id for p in pairs[1:]]


# --- catalog checksum -------------------------------------------------------
#
# Settled against the live archive 2026-07-27: CMR publishes a per-file MD5 for
# NISAR GUNW, but asf_search's flat `md5sum` property is None for these
# granules. Reading only `md5sum` throws away a digest the archive does publish
# and silently downgrades every download to the unverified path.


def _props(**extra) -> dict:
    base = {
        "sceneName": (
            "NISAR_L2_PR_GUNW_009_155_D_094_010_2000_SH_20260107T231703_20260107T231737_"
            "20260119T231703_20260119T231738_X05010_N_P_J_001"
        ),
        "pathNumber": 155,
        "frameNumber": 94,
        "flightDirection": "DESCENDING",
        "url": "https://example.invalid/g.h5",
    }
    base.update(extra)
    return base


def test_md5_read_from_the_per_file_checksum_when_the_flat_property_is_none():
    pair = pair_from_asf_properties(
        _props(
            md5sum=None,
            archiveAndDistributionInformation=[
                {"Name": "g_LATLON.png", "Checksum": {"Value": "aaa", "Algorithm": "MD5"}},
                {"Name": "g.h5", "Checksum": {"Value": "499bb59ac8e2622f", "Algorithm": "MD5"}},
            ],
        ),
        "provisional",
    )
    assert pair.md5 == "499bb59ac8e2622f", "must pick the HDF5's digest, not a browse image's"


def test_flat_md5sum_property_still_wins_when_present():
    pair = pair_from_asf_properties(_props(md5sum="flat-digest"), "provisional")
    assert pair.md5 == "flat-digest"


def test_missing_checksum_is_none_not_an_error():
    assert pair_from_asf_properties(_props(), "beta").md5 is None
    assert (
        pair_from_asf_properties(_props(archiveAndDistributionInformation="?"), "beta").md5 is None
    )
    assert (
        pair_from_asf_properties(
            _props(
                archiveAndDistributionInformation=[
                    {"Name": "g.h5", "Checksum": {"Algorithm": "SHA256", "Value": "x"}}
                ]
            ),
            "beta",
        ).md5
        is None
    ), "a non-MD5 algorithm must not be passed off as an MD5"


def test_baseline_rounds_across_day_boundary():
    """A 12-day repeat whose secondary starts minutes earlier in the day
    truncates to 11 with timedelta.days — the archive does this constantly,
    and truncation silently discarded half the usable pairs."""
    pair = make_pair(89, 175, "2026-06-20T23:50:00", "2026-07-02T23:35:00")
    assert (pair.secondary_start - pair.reference_start).days == 11  # the trap
    assert pair.temporal_baseline_days == 12  # the fix


def test_dedupe_prefers_full_coverage_then_latest():
    from understory_core.discovery import dedupe_pairs

    def variant(granule_id: str):
        p = make_pair(89, 175, "2026-06-20T09:00", "2026-07-02T09:00")
        object.__setattr__(p, "granule_id", granule_id)
        return p

    partial = variant("NISAR_L2_PR_GUNW_x_X05010_N_P_J_001")
    full_old = variant("NISAR_L2_PR_GUNW_x_X05010_N_F_J_001")
    full_new = variant("NISAR_L2_PR_GUNW_x_X05010_N_F_J_002")
    other_pair = make_pair(89, 175, "2026-07-02T09:00", "2026-07-14T09:00")

    kept = dedupe_pairs([partial, full_old, full_new, other_pair])
    assert len(kept) == 2
    assert kept[0].granule_id == "NISAR_L2_PR_GUNW_x_X05010_N_F_J_002"
    assert kept[1] == other_pair


@pytest.mark.parametrize(
    ("better", "worse"),
    [
        # A precise-orbit full frame against a partial one, in either orbit class.
        ("X05010_P_F_J_001", "X05010_P_P_J_002"),
        ("X05010_M_F_J_001", "X05010_N_P_J_009"),
        # A newer processing version wins whatever its orbit code or environment letter.
        ("P05040_P_F_J_001", "P05023_N_F_J_001"),
        ("P05040_N_F_J_001", "X05023_N_F_J_001"),
        ("P05040_P_F_J_001", "P05040_N_F_J_001"),
        ("P05040_P_F_J_002", "P05040_P_F_J_001"),
    ],
)
def test_dedupe_reads_the_name_fields_by_position(better, worse):
    from understory_core.discovery import dedupe_pairs

    def variant(tail: str):
        p = make_pair(89, 175, "2026-06-20T09:00", "2026-07-02T09:00")
        object.__setattr__(p, "granule_id", f"NISAR_L2_PR_GUNW_x_{tail}")
        return p

    for order in ([better, worse], [worse, better]):
        kept = dedupe_pairs([variant(tail) for tail in order])
        assert [p.granule_id for p in kept] == [f"NISAR_L2_PR_GUNW_x_{better}"]


def test_size_comes_only_from_the_hdf5_entry():
    from understory_core.discovery import _h5_size_bytes

    assert _h5_size_bytes({"bytes": {"a.png": {"bytes": 10}, "a.xml": {"bytes": 2}}}) is None
    assert _h5_size_bytes({"bytes": {"a.png": {"bytes": 10}, "a.h5": {"bytes": 99}}}) == 99


def test_a_bad_request_is_not_retried():
    import asf_search as asf
    from understory_core.discovery import _with_retry

    calls = []

    def op():
        calls.append(1)
        raise asf.exceptions.ASFSearch4xxError("400 bad parameter")

    with pytest.raises(asf.exceptions.ASFSearch4xxError):
        _with_retry(op, base_delay_s=0.0)
    assert len(calls) == 1


class _Results(list):
    def __init__(self, items, complete):
        super().__init__(items)
        self.complete = complete

    def raise_if_incomplete(self):
        import asf_search as asf

        if not self.complete:
            raise asf.exceptions.ASFSearchError("incomplete")


def test_an_incomplete_search_is_retried_and_the_end_date_is_inclusive(monkeypatch):
    import asf_search as asf
    from understory_core.aoi import AreaOfInterest

    seen = []
    answers = [_Results([], complete=False), _Results([], complete=True)]

    def fake_search(**kwargs):
        seen.append(kwargs)
        return answers[len(seen) - 1]

    monkeypatch.setattr(asf, "search", fake_search)
    monkeypatch.setattr("time.sleep", lambda _s: None)
    ring = [[-55.0, -5.0], [-54.9, -5.0], [-54.9, -4.9], [-55.0, -4.9], [-55.0, -5.0]]
    aoi = AreaOfInterest(name="t", geometry={"type": "Polygon", "coordinates": [ring]})
    search_gunw_pairs(aoi, date(2026, 7, 3), date(2026, 8, 8))
    assert len(seen) == 2
    assert seen[0]["end"] == "2026-08-08T23:59:59Z"
    # A datetime is a date too; only its day goes into the bound.
    seen.clear()
    answers[0] = _Results([], complete=True)
    search_gunw_pairs(aoi, date(2026, 7, 3), datetime(2026, 8, 8, 6, 30))
    assert seen[0]["end"] == "2026-08-08T23:59:59Z"
