# Performance and capacity

Understory includes a harness (a test rig) that measures capacity repeatably. It does not claim one
speed figure that holds everywhere. Capacity depends on the machine, the chosen GUNW layer,
the AOI (area of interest) size, how many image pairs are in the stack, and how the archive and
network behave. A report holds only for the settings and git revision written inside it.

## What is gated

`understory-load` runs the real processing steps (baseline, anomaly, persistence and clustering) on
synthetic arrays: generated test data, not real images, but with the same dimensions as NISAR data.
It checks four service-level objectives, or SLOs (targets the system must meet):

| Objective | Gate | Why it exists |
|---|---:|---|
| Cycle utilization | <= 0.70 | A 12-day cycle must clear before the next one arrives, with headroom. |
| Alert service-time p95 | <= 5% of the 21-day lead criterion | Engineering delay must not consume the scientific advantage. |
| Peak resident memory | <= 75% of a 16 GB node | Avoid mid-cycle out-of-memory failures. |
| Failure rate | 0% | A silently missing frame group is not an acceptable alerting mode. |

Utilization is the share of each cycle the work takes up. p95 is the slow end: only one alert in
twenty takes longer.

The `ci-smoke` scenario is a short run that checks nothing got worse. It is too small on purpose,
and GitHub's shared machines vary too much, to show real deployment capacity. Unit tests check the
harness maths and SLO checks on every pull request. Capacity runs are done deliberately, on the
hardware being judged.

## What the harness does not prove

- It does not measure ASF download speed, Earthdata login, redirects, or renewal of temporary S3
  credentials.
- It does not show how well detection works (sensitivity, precision or recall) on real NISAR
  images.
- It does not test a scheduler across many machines, a hosted API, shared review state, or long
  continuous running.
- It does not make an 80 m product a scientific stand-in for the chosen 20 m coherence layer.

Downloads can now resume, retry a limited number of times, check sizes against the catalog and MD5
checksums where given, and keep a lasting record of what was ingested. Stack building adds one pair
at a time and refuses to resume from an unclear state. These keep results correct. Network speed
still needs its own measured scenario, on real granules we are allowed to fetch.

## Reproduce a decision

```bash
make load-test
make load-test-full
uv run understory-load --rescore reports/<report>.json
```

Reports hold the scenario, dimensions, worker count, compression factor, machine, git revision,
timing for each item, memory samples, and the resulting `PASS`, `FAIL`, or `INSUFFICIENT_DATA`
verdict. Quote a capacity number only if its report is kept.

## Production decision

Keep running batch jobs on one local machine until a named pilot partner gives real needs for jobs
at once, speed of results, and how long data is kept. Before a hosted release, add a
network-download scenario, a long test across many cycles, and a cost report on the planned
hardware. Scaling up does not block the science now; real labels and real-data checks do.
