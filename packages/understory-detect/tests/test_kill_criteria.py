from understory_detect.kill_criteria import evaluate, format_table
from understory_detect.scoring import BenchmarkReport, MatchingTolerances


def report_with(**overrides) -> BenchmarkReport:
    defaults = dict(
        benchmark="test",
        detector="v0-filters",
        detector_version="0.1.0",
        labels_version="0.1.0",
        methodology_version="0.1.0",
        tolerances=MatchingTolerances(),
        n_events=10,
        n_detections=10,
        true_positives=8,
        false_positives=2,
        false_negatives=2,
        event_precision=0.8,
        event_recall=0.8,
        f1=0.8,
    )
    defaults.update(overrides)
    return BenchmarkReport.model_validate(defaults)


def by_name(verdict):
    return {c.name: c for c in verdict.criteria}


def strong(**overrides):
    """A benchmark big enough for each range to clear its line."""
    values = dict(
        n_events=120,
        n_detections=100,
        true_positives=80,
        false_positives=20,
        false_negatives=40,
        event_precision=0.8,
        event_recall=80 / 120,
        median_lead_over_optical_days=30.0,
        n_events_with_optical_record=20,
        n_lead_samples=20,
        lead_samples_days=list(range(22, 42)),
        recall_by_area_ha={"1-2": 0.7, "2-5": 0.9},
        events_by_area_ha={"1-2": 10, "2-5": 10},
    )
    values.update(overrides)
    return report_with(**values)


def test_all_pass_on_strong_real_benchmark():
    verdict = evaluate(strong(), synthetic=False)
    assert by_name(verdict)["precision"].status == "PASS"
    assert by_name(verdict)["min-detectable-size"].status == "PASS"
    assert by_name(verdict)["lead-over-optical"].status == "PASS"
    assert verdict.alive


def test_low_precision_is_a_kill():
    # 30 of 100: the whole 95 % range (21-40 %) sits under 70 %.
    report = strong(true_positives=30, false_positives=70, event_precision=0.3)
    verdict = evaluate(report, synthetic=False)
    assert by_name(verdict)["precision"].status == "FAIL"
    assert not verdict.alive


def test_one_lucky_match_is_not_a_pass():
    report = report_with(
        n_events=1,
        n_detections=1,
        true_positives=1,
        false_positives=0,
        false_negatives=0,
        event_precision=1.0,
        event_recall=1.0,
        f1=1.0,
    )
    criterion = by_name(evaluate(report, synthetic=False))["precision"]
    assert criterion.status == "INSUFFICIENT_DATA"
    assert "95% range 21%-100%" in criterion.observed
    assert "too few detections" in criterion.note


def test_ten_detections_at_80_percent_cannot_call_it_yet():
    # 8 of 10 looks like a pass, but the range runs from 49 % to 94 %.
    criterion = by_name(evaluate(report_with(), synthetic=False))["precision"]
    assert criterion.status == "INSUFFICIENT_DATA"


def test_one_lucky_lead_is_not_a_pass():
    report = strong(median_lead_over_optical_days=40.0, n_lead_samples=1, lead_samples_days=[40])
    criterion = by_name(evaluate(report, synthetic=False))["lead-over-optical"]
    assert criterion.status == "INSUFFICIENT_DATA"
    assert "no 95% range below 6 matched leads" in criterion.observed


def test_short_leads_across_enough_events_are_a_kill():
    report = strong(median_lead_over_optical_days=9.5, lead_samples_days=list(range(20)))
    criterion = by_name(evaluate(report, synthetic=False))["lead-over-optical"]
    assert criterion.status == "FAIL"
    assert "95% range 5-14 days" in criterion.observed


def test_leads_either_side_of_21_days_are_not_called():
    leads = [5, 8, 12, 15, 18, 20, 22, 25, 28, 30, 33, 36]
    report = strong(median_lead_over_optical_days=21.0, n_lead_samples=12, lead_samples_days=leads)
    criterion = by_name(evaluate(report, synthetic=False))["lead-over-optical"]
    assert criterion.status == "INSUFFICIENT_DATA"
    assert "too few matched leads" in criterion.note


def test_min_size_shows_how_many_events_each_share_is_of():
    criterion = by_name(evaluate(strong(), synthetic=False))["min-detectable-size"]
    assert "1-2 ha: 70% of 10" in criterion.observed
    assert "one find passes" in criterion.note


def test_missing_evidence_is_insufficient_not_fail():
    report = report_with()  # no optical records, no small-size bins
    verdict = evaluate(report, synthetic=False)
    assert by_name(verdict)["min-detectable-size"].status == "INSUFFICIENT_DATA"
    assert by_name(verdict)["lead-over-optical"].status == "INSUFFICIENT_DATA"
    assert verdict.alive  # unknown is not dead


def test_small_events_never_found_is_a_kill():
    report = report_with(recall_by_area_ha={"0-1": 0.0, "1-2": 0.0, "20+": 1.0})
    verdict = evaluate(report, synthetic=False)
    assert by_name(verdict)["min-detectable-size"].status == "FAIL"


def test_synthetic_runs_give_no_verdict():
    report = strong(
        true_positives=30,
        false_positives=70,
        event_precision=0.3,
        recall_by_area_ha={},
        events_by_area_ha={},
    )
    verdict = evaluate(report, synthetic=True)
    lead = by_name(verdict)["lead-over-optical"]
    precision = by_name(verdict)["precision"]
    assert (lead.status, lead.scaffold_status) == ("SYNTHETIC", "PASS")
    assert (precision.status, precision.scaffold_status) == ("SYNTHETIC", "FAIL")
    assert by_name(verdict)["min-detectable-size"].status == "INSUFFICIENT_DATA"
    table = format_table(verdict)
    assert "verdict: none" in table
    assert "thesis alive" not in table and "KILL" not in table


def test_a_run_that_finds_nothing_does_not_read_as_alive():
    report = report_with(n_detections=0, true_positives=0, event_precision=0.0, event_recall=0.0)
    verdict = evaluate(report, synthetic=False)
    criterion = by_name(verdict)["precision"]
    assert criterion.status == "FAIL"
    assert "no detections against 10 confirmed events" in criterion.observed
    assert not verdict.alive


def test_precision_shows_recall_and_says_recall_is_not_gated():
    criterion = by_name(evaluate(report_with(), synthetic=False))["precision"]
    assert "at recall 80% (8/10)" in criterion.observed
    assert "not gated" in criterion.note


def test_lead_names_the_matched_sample_not_every_optical_record():
    report = report_with(
        median_lead_over_optical_days=30.0,
        n_events_with_optical_record=50,
        n_lead_samples=1,
        lead_samples_days=[30],
    )
    criterion = by_name(evaluate(report, synthetic=False))["lead-over-optical"]
    assert "median of 1 matched" in criterion.observed
    assert "50 confirmed events carry an optical date" in criterion.observed
    assert "matched events only" in criterion.note
