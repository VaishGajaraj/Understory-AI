# understory-perf

A load and speed test rig (harness) for the Understory detection pipeline.

It answers one question with numbers, not adjectives:

> **How many AOIs (areas of interest) can this pipeline watch on a given machine without falling
> behind NISAR's 12-day repeat cycle for good — and where does it break?**

None of the science packages import this. It drives them from above, which is why it sits at the
top of the import-linter layer stack (the tool that enforces which code may import which).

## Why utilization is the number that matters

NISAR, a NASA and Indian radar satellite, delivers new data every 12 days and never stops. If one
cycle's work takes longer than one cycle, the backlog grows every 12 days and waiting never clears
it. So the ship / no-ship decision rests on utilization (the work arriving divided by what the
machine can handle), not on a delay percentile. Delay says how bad it feels; utilization says
whether the system can keep up at all.

Delay still has a hard limit, and it comes from the science, not from operations taste:
`kill_criteria.LEAD_OVER_OPTICAL_MIN_DAYS` requires that detections come a median of 21 days ahead
of optical (camera-based) alert systems. Every hour an alert waits in a queue comes off that lead.
The harness gives processing 5% of that margin — about 25 hours.

Limits live in `slo.py`. They are written down before the run and checked automatically, in the
same way as `understory_detect.kill_criteria`.

## Running it

```bash
uv run understory-load packages/understory-perf/scenarios/cycle-burst.yaml
make load-test          # the CI-sized scenario
make load-test-full     # every scenario, including the ones expected to fail
```

The exit status is 0 when every objective passes and 1 when any fails, so a scenario can block a
deploy.

Judging a saved run again costs nothing:

```bash
uv run understory-load --rescore reports/cycle-burst-9.json
```

The timings for each item are the costly part of a load run, and every other number is worked out
from them alone. Use this when an SLO (service-level objective, a target the system must meet)
limit changes and old runs need judging against it again — or when a derived number turns out to
have been worked out wrongly, which has already happened once (see "compression" below).

## Compression: what it speeds up and what it does not

A 12-day cycle cannot be replayed in real time, so by default scenarios squeeze the *gaps between
arrivals* (`compression: 1e-4` replays the pattern ~10,000x faster). Processing times, memory and
throughput are measured on the real detector with real-sized arrays and are never scaled.

That difference is easy to get wrong, and the harness did get it wrong. Dividing real processing
seconds by a squeezed deadline overstated utilization by 1/compression: it reported 2.11 for work
that really used 0.02% of a cycle. Two rules follow, and tests now hold both in place:

- **`utilization` is measured against the real deadline** and does not change with compression. It
  is the capacity number and the ship / no-ship decision.
- **`burst_utilization`** reports the squeezed window the run actually went through. It is a stress
  number, not a capacity number: it says how far past a sustainable arrival rate the pipeline was
  pushed and still finished.

In the same way, start-to-finish delay measured with squeezed arrivals is a stress result. The
`alert-latency-p95` objective instead replays the measured processing times (failed items' too)
through a first-come, first-served queue at the real planned arrival times
(`RunResult.real_latencies`). At a steady pace that equals the processing time. A backlog that
arrives all at once, or a burst, waits in the queue, and the wait counts. The squeezed figure goes
in the objective's note so no one mistakes it for a prediction.

`timeout_seconds` is how long a run may go on after its last item is due. When it passes, running
workers are stopped and every unfinished item is recorded as a failure under its own AOI and frame
group. A worker that the operating system kills is recorded the same way instead of ending the run.

## Scenarios

| Scenario | Shape | What it tells you |
|---|---|---|
| `steady-cycle.yaml` | Arrivals spread across the cycle | Sustainable throughput — the load that never stops |
| `cycle-burst.yaml` | Same volume in 5% of the window | Burst tolerance, isolated from raw throughput |
| `reprocess-backlog.yaml` | Whole archive at t=0 | The Q4 2026 calibrated-reprocessing campaign |
| `fine-posting.yaml` | 20 m instead of 80 m coherence | 16x the pixels; the scientifically necessary case, and the one that breaks first |

Comparing `steady-cycle` with `cycle-burst` is why both exist: the volume is the same, so any
difference comes from bursts and not from capacity.

## What is synthetic, and what that costs

Stacks are generated in memory at the real shape, data type and size instead of being downloaded
from ASF. A single 24-pair stack over one frame at 20 m spacing is ~46 GB to download; nobody
re-runs that for every commit, and a load test nobody runs is not a load test. The generated array
uses the same memory and compute path.

It cannot tell you anything about ASF itself: real download speed, Earthdata login, S3 credential
expiry, or HDF5 unpacking on real granules (archive files). `tasks.ingest_task` measures that
separately on granules saved on disk, and those numbers must not be guessed from a synthetic run.

The *gaps between arrivals* are squeezed (a 12-day cycle cannot be run in real time); every report
records the compression factor. Processing times, memory and throughput are measured and never
scaled.

## Reading a report

Reports are JSON written by the program. Any capacity number quoted elsewhere in the project should
trace back to one, the same rule as for benchmark tables. Each report holds the git revision, the
machine it ran on, the full run settings, the timing for each item, and the SLO verdict.

The two numbers to read first:

- `capacity.aoi_at_slo_utilization` — how many AOIs this setup supports while keeping the SLO's
  spare room.
- `slo.objectives[].status` — `PASS`, `FAIL`, or `INSUFFICIENT_DATA`.

Normal CI (the automatic tests) checks the harness maths. Run the synthetic workload itself on the
hardware being judged; timings from shared CI machines are not evidence for a deployment. Where the
decision line sits is written up in [`docs/PERFORMANCE.md`](../../docs/PERFORMANCE.md).
