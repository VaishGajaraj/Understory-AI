"""The report-side provenance block: what a reader gets, and what it refuses.

The toy benchmark exercises the all-null path (a synthetic scene has no
instrument). These cover the populated path — a stack whose granules carried
ephemeris — and the join between stack attributes and report JSON.
"""

from __future__ import annotations

import json

from understory_core.decorrelation import DEFAULT_CLASS
from understory_detect.cli import _provenance_block


def stack_attrs(**overrides) -> dict:
    attrs = {
        "looks_nominal": 12,
        "looks_nominal_per_granule": json.dumps({"G-1": 12, "G-2": 12}),
        "looks_effective": 8.4,
        "looks_effective_reason": None,
        "looks_effective_method": "invert E|gamma| over open water",
        "looks_effective_n_samples": 40_000,
        "dem_ids": ["COP30_v1"],
        "b_perp_gate_m": 1000.0,
        "pair_geometry": json.dumps(
            [
                {
                    "granule_id": "G-1",
                    "b_perp_near_m": 110.0,
                    "b_perp_mid_m": 140.0,
                    "b_perp_far_m": 165.0,
                    "temporal_baseline_days": 12,
                    "dem_id": "COP30_v1",
                    "source": "computed-from-orbit-ephemeris",
                },
                {"granule_id": "G-2", "source": "unavailable"},
            ]
        ),
        "disqualified_pairs": json.dumps(
            [{"granule_id": "G-3", "reason": "dem-mismatch: reference != secondary"}]
        ),
    }
    attrs.update(overrides)
    return attrs


def test_json_string_attrs_are_reported_as_real_json():
    """Zarr stores these as strings; a report reader must not have to parse."""
    block = _provenance_block(stack_attrs())
    assert isinstance(block["pair_geometry"], list)
    assert block["pair_geometry"][0]["b_perp_mid_m"] == 140.0
    assert block["disqualified_pairs"][0]["granule_id"] == "G-3"
    assert block["looks_nominal_per_granule"] == {"G-1": 12, "G-2": 12}


def test_measured_looks_travel_with_the_method_that_produced_them():
    block = _provenance_block(stack_attrs())
    assert block["looks_effective"] == 8.4
    assert block["looks_effective_method"]
    assert block["looks_effective_n_samples"] == 40_000


def test_unmeasured_looks_are_null_with_a_reason():
    block = _provenance_block(
        stack_attrs(looks_effective=None, looks_effective_reason="no open water in AOI")
    )
    assert block["looks_effective"] is None
    assert block["looks_effective_reason"] == "no open water in AOI"
    # The nominal count is still reported, and is never promoted in its place.
    assert block["looks_nominal"] == 12


def test_predicted_band_is_emitted_per_pair_with_geometry():
    block = _provenance_block(stack_attrs())
    bands = block["predicted_coherence"]
    assert len(bands) == 1  # only the pair with real ephemeris
    band = bands[0]
    assert band["granule_id"] == "G-1"
    assert band["land_cover_class"] == DEFAULT_CLASS
    assert band["gamma_pred_low"] < band["gamma_pred"] < band["gamma_pred_high"]
    assert band["priors_version"]


def test_pairs_without_ephemeris_get_no_invented_band():
    """A band computed from an absent baseline would be a fabricated number."""
    block = _provenance_block(stack_attrs())
    assert [b["granule_id"] for b in block["predicted_coherence"]] == ["G-1"]
    assert any(record["source"] == "unavailable" for record in block["pair_geometry"])


def test_missing_attrs_degrade_to_nulls_not_crashes():
    """A schema-1 stack must still produce a readable report."""
    block = _provenance_block({})
    assert block["looks_effective"] is None
    assert block["pair_geometry"] == []
    assert block["disqualified_pairs"] == []
    assert block["predicted_coherence"] == []


def test_corrupt_json_attr_does_not_take_the_report_down():
    block = _provenance_block(stack_attrs(pair_geometry="{not json"))
    assert block["pair_geometry"] == []
    assert block["predicted_coherence"] == []


def test_predicted_band_uses_the_detectors_own_priors():
    from understory_core.priors import ClassPrior, PriorSet
    from understory_detect.cli import _predicted_coherence

    record = {
        "granule_id": "g1",
        "source": "computed-from-orbit-ephemeris",
        "b_perp_mid_m": 50.0,
        "temporal_baseline_days": 12.0,
    }

    class Config:
        land_cover_class = "tree-cover"

    class Fitted:
        config = Config()
        priors = PriorSet(
            version="fitted-test",
            source="test",
            classes={"tree-cover": ClassPrior(tau_days=40.0, ceiling=0.6)},
        )

    builtin = _predicted_coherence([record])[0]
    fitted = _predicted_coherence([record], Fitted())[0]
    assert fitted["priors_version"] == "fitted-test"
    assert fitted["class_ceiling"] == 0.6
    assert fitted["gamma_pred"] != builtin["gamma_pred"]
