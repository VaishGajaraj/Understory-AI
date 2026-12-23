"""Kill criteria as code — the go/no-go gate stated before building.

The project lives or dies on three numbers (METHODOLOGY.md sec 5), so they are
defined here, evaluated on every benchmark report, and echoed into the report
itself. If the verdict were assembled by hand it would read as theatre.

A criterion can be PASS, FAIL, or INSUFFICIENT_DATA — and the honest state
matters: a toy benchmark cannot prove the 2 ha criterion, and a label set with
no optical record cannot prove the lead criterion. Only real granules against
external ground truth can turn everything green.

A number must also be sure enough. Precision and lead read PASS only when
their 95 % range lies wholly on the passing side of the line, and FAIL only
when it lies wholly on the failing side; a range that crosses the line reads
INSUFFICIENT_DATA, because more labels could still go either way. Without
this, one lucky match was 100 % precision and one lucky lead was a 21-day
median. The ranges and their sources are in ``intervals``.

A synthetic benchmark cannot pass or fail a kill criterion at all. Its
criteria report SYNTHETIC, with the result the same numbers would have given
on real data kept beside it as ``scaffold_status``, so a test can still check
that the scaffolding works without the report reading as a verdict.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

from understory_detect.intervals import median_range, wilson
from understory_detect.scoring import BenchmarkReport

# The three thresholds, verbatim from the methodology document.
PRECISION_MIN = 0.70
MIN_DETECTABLE_HA = 2.0
LEAD_OVER_OPTICAL_MIN_DAYS = 21.0

Status = Literal["PASS", "FAIL", "INSUFFICIENT_DATA", "SYNTHETIC"]


class Criterion(BaseModel):
    name: str
    threshold: str
    observed: str
    status: Status
    note: str = ""
    # On synthetic data: what the same numbers would give on real data.
    scaffold_status: Status | None = None


class KillCriteriaVerdict(BaseModel):
    criteria: list[Criterion]
    synthetic: bool = False

    @property
    def alive(self) -> bool:
        """The thesis survives while nothing has FAILED (synthetic runs never FAIL)."""
        return all(c.status != "FAIL" for c in self.criteria)


def evaluate(report: BenchmarkReport, *, synthetic: bool) -> KillCriteriaVerdict:
    criteria = [
        _precision(report),
        _min_size(report),
        _lead(report),
    ]
    if synthetic:
        for criterion in criteria:
            if criterion.status in ("PASS", "FAIL"):
                criterion.scaffold_status = criterion.status
                criterion.status = "SYNTHETIC"
                criterion.note = (
                    criterion.note + " synthetic data: no verdict, scaffolding only"
                ).strip()
    return KillCriteriaVerdict(criteria=criteria, synthetic=synthetic)


def _precision(report: BenchmarkReport) -> Criterion:
    if report.n_events == 0:
        return Criterion(
            name="precision",
            threshold=f">= {PRECISION_MIN:.0%}",
            observed="no confirmed events in label set",
            status="INSUFFICIENT_DATA",
        )
    if report.n_detections == 0:
        # 0 of 0 has no precision, but a run that finds none of its confirmed
        # events has not shown the method works, so it must not read as alive.
        return Criterion(
            name="precision",
            threshold=f">= {PRECISION_MIN:.0%}",
            observed=f"no detections against {report.n_events} confirmed events (recall 0%)",
            status="FAIL",
            note="precision is undefined with no detections; check the stack is not empty",
        )
    lo, hi = wilson(report.true_positives, report.n_detections)
    status: Status = _against_line(lo, hi, PRECISION_MIN)
    return Criterion(
        name="precision",
        threshold=f">= {PRECISION_MIN:.0%}",
        observed=(
            f"{report.event_precision:.0%} ({report.true_positives}/{report.n_detections}, "
            f"95% range {lo:.0%}-{hi:.0%}) at recall {report.event_recall:.0%} "
            f"({report.true_positives}/{report.n_events})"
        ),
        status=status,
        # METHODOLOGY.md section 5 asks for precision "at operationally useful
        # recall" but states no recall figure, so recall is shown, not gated.
        note=" ".join(
            part
            for part in (
                _unsure_note(status, "detections"),
                "recall is reported beside precision but not gated: no recall floor was stated",
            )
            if part
        ),
    )


def _against_line(lo: float, hi: float, line: float) -> Status:
    """PASS when the whole range clears the line, FAIL when all of it misses."""
    if lo >= line:
        return "PASS"
    if hi < line:
        return "FAIL"
    return "INSUFFICIENT_DATA"


def _unsure_note(status: Status, what: str) -> str:
    if status != "INSUFFICIENT_DATA":
        return ""
    return f"the 95% range crosses the line: too few {what} to call PASS or FAIL;"


def _min_size(report: BenchmarkReport) -> Criterion:
    # Detectability at or below the threshold: any populated bin whose upper
    # bound is <= MIN_DETECTABLE_HA must show nonzero recall.
    small_bins = {
        name: value
        for name, value in report.recall_by_area_ha.items()
        if _bin_upper(name) <= MIN_DETECTABLE_HA
    }
    if not small_bins:
        return Criterion(
            name="min-detectable-size",
            threshold=f"events <= {MIN_DETECTABLE_HA:g} ha detectable",
            observed="no labeled events at or below the threshold size",
            status="INSUFFICIENT_DATA",
            note="needs controlled-disturbance ground truth (eastern-woodland benchmark)",
        )
    detected = any(value > 0 for value in small_bins.values())
    counts = report.events_by_area_ha

    def shown(name: str, recall: float) -> str:
        n = counts.get(name)
        return f"{name} ha: {recall:.0%}" + (f" of {n}" if n else "")

    return Criterion(
        name="min-detectable-size",
        threshold=f"events <= {MIN_DETECTABLE_HA:g} ha detectable",
        observed=", ".join(shown(k, v) for k, v in sorted(small_bins.items())) + " recall",
        status="PASS" if detected else "FAIL",
        # The criterion as stated asks whether such events can be detected at
        # all; one detection passes it. The recall above is the number to read.
        # Unlike the other two, this criterion states no number, so no range can
        # be held against one: a single find still passes it. METHODOLOGY.md
        # section 5 asks for a recall floor to be set before real data arrives.
        note=(
            "detectable means at least one found; no recall floor was stated, so one "
            "find passes. Bins are half-open, so a 2.0 ha event counts in 2-5 ha"
        ),
    )


def _lead(report: BenchmarkReport) -> Criterion:
    if report.median_lead_over_optical_days is None:
        return Criterion(
            name="lead-over-optical",
            threshold=f">= {LEAD_OVER_OPTICAL_MIN_DAYS:g} days median",
            observed=(
                f"{report.n_events_with_optical_record} events carry an optical record, "
                "none matched"
                if report.n_events_with_optical_record
                else "no optical alert records in label set"
            ),
            status="INSUFFICIENT_DATA",
        )
    samples = report.lead_samples_days
    bounds = median_range([float(v) for v in samples]) if samples else None
    if bounds is None:
        status: Status = "INSUFFICIENT_DATA"
        spread = (
            "no 95% range below 6 matched leads"
            if samples
            else "the report does not list the leads, so no range"
        )
    else:
        status = _against_line(bounds[0], bounds[1], LEAD_OVER_OPTICAL_MIN_DAYS)
        spread = f"95% range {bounds[0]:g}-{bounds[1]:g} days"
    notes = [
        _unsure_note(status, "matched leads") if bounds is not None else "",
        "the median is over matched events only; missed events have no lead"
        if report.n_lead_samples < report.n_events_with_optical_record
        else "",
    ]
    return Criterion(
        name="lead-over-optical",
        threshold=f">= {LEAD_OVER_OPTICAL_MIN_DAYS:g} days median",
        observed=f"{report.median_lead_over_optical_days:g} days "
        f"(median of {report.n_lead_samples} matched, {spread}; "
        f"{report.n_events_with_optical_record} confirmed events carry an optical date)",
        status=status,
        note=" ".join(n for n in notes if n),
    )


def _bin_upper(bin_name: str) -> float:
    if bin_name.endswith("+"):
        return float("inf")
    return float(bin_name.split("-")[1])


def format_table(verdict: KillCriteriaVerdict) -> str:
    lines = ["kill criteria:"]
    for criterion in verdict.criteria:
        note = f"  ({criterion.note})" if criterion.note else ""
        scaffold = f" (scaffold: {criterion.scaffold_status})" if criterion.scaffold_status else ""
        lines.append(
            f"  [{criterion.status:^17s}] {criterion.name}{scaffold}: {criterion.observed} "
            f"vs {criterion.threshold}{note}"
        )
    if verdict.synthetic:
        lines.append("  verdict: none (synthetic data cannot pass or fail a kill criterion)")
    else:
        lines.append(f"  verdict: {'thesis alive' if verdict.alive else 'KILL CONDITION MET'}")
    return "\n".join(lines)
