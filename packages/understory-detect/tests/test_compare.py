"""The comparison table is lifted from reports, never computed separately."""

from understory_detect.compare import comparison_row, render_table


def report(**overrides):
    base = {
        "benchmark": "geom",
        "detector": "v1-physics",
        "detector_version": "0.1.0",
        "event_precision": 1.0,
        "event_recall": 0.6666,
        "f1": 0.8,
        "false_positives": 0,
        "false_negatives": 1,
        "median_detection_latency_days": 24.0,
        "diagnostics": {"n_passes": 10, "suppressed_passes": [], "candidate_fraction_by_pass": []},
        "kill_criteria": {"synthetic": True, "criteria": []},
    }
    return {**base, **overrides}


def test_row_rounds_and_counts_lost_passes():
    row = comparison_row(report())
    assert row["event_recall"] == 0.667
    assert row["suppressed_passes"] == 0
    assert row["detector"] == "v1-physics 0.1.0"


def test_reports_without_diagnostics_show_a_dash_not_zero():
    row = comparison_row(report(diagnostics=None))
    assert row["suppressed_passes"] is None
    assert "| — |" in render_table([row])


def test_synthetic_rows_carry_the_disclaimer():
    assert "Synthetic rows are scaffolding" in render_table([comparison_row(report())])
