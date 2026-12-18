# Understory

[![check](https://github.com/VaishGajaraj/Understory-AI/actions/workflows/check.yml/badge.svg)](https://github.com/VaishGajaraj/Understory-AI/actions/workflows/check.yml)

**An open benchmark for detecting ground disturbance beneath forest canopy using free NISAR L-band radar.**

Most forest monitoring can't see under trees. Optical satellites are blocked by cloud and canopy; short-wavelength radar scatters off the treetops. NISAR's L-band radar penetrates the canopy further and returns partly from the ground — and repeat-pass interferometric **coherence change detection** may reveal where the ground physically changed between two passes, including under canopy: logging skid trails, access roads, mining pits. That is the hypothesis under test, not a result. What is measured so far: 74 real-data studies at C-band (Sentinel-1) over twelve forests, written up in [docs/WHITEPAPER.md](docs/WHITEPAPER.md) section 4, with every number traced to a file in [results/public-coherence/](results/public-coherence/README.md). The first of them found that closed forest already sits near the estimator floor and that clearing *raised* coherence rather than lowering it. Synthetic benchmarks exist only to test the code; they are scaffolding, not evidence about real forests. Nothing has yet been measured at L-band.

This project is scoped as a question, not a platform:

> **Can NISAR L-band coherence detect documented forest degradation events — how early, at what minimum event size, and at what false-alarm rate?**

Nobody knows the answer on real NISAR data yet. We intend to publish it, favorable or not.

**Understory is research first** — the short-term goal is one paper (physics-normalized L-band coherence change detection + this open benchmark, targeted at IEEE JSTARS; plan and de-risk gates in [docs/RESEARCH.md](docs/RESEARCH.md)). More broadly: a reproducible methods-plus-benchmark contribution — the framework for separating anthropogenic disturbance from natural decorrelation in L-band coherence time series, an openly versioned ground-truth library, and machine-generated results a reviewer can re-run. If you use the benchmark, harness, or labels, cite via [CITATION.cff](CITATION.cff).

The working paper, [docs/WHITEPAPER.md](docs/WHITEPAPER.md), explains the code, the results so far (every result from real, public data; generated scenes are used only to test the code), and what they are useful for in the NISAR community.

For one buyer, [docs/PILOT_EUDR.md](docs/PILOT_EUDR.md) turns those results into a pilot report: what a cut-off-year radar check adds for EU operators screening plots under the EU Deforestation Regulation, which applies from 30 December 2026, and where it does not help. `understory-screen-plots` runs that check on a buyer's own plot file and writes one sheet per plot. For researchers studying forest loss in Central America, [docs/CLEARING_PATCHES.md](docs/CLEARING_PATCHES.md) checks which clearing patches the radar watch sees, by size, distance to earlier loss and season.

## Repository layout

This is a monorepo. Python packages carry the science and pipeline (the MVP); TypeScript carries the viewer and any web-facing layers.

| Path | Language | What it is |
|---|---|---|
| [`packages/understory-core`](packages/understory-core) | Python | Data plumbing: NISAR granule discovery/retrieval (ASF), coherence stack construction, tiling, caching. Application-agnostic. |
| [`packages/understory-detect`](packages/understory-detect) | Python | The science: seasonal coherence baselines, anomaly detection, persistence/geometry filters, and the scoring harness. Detectors are pluggable. |
| [`packages/understory-labels`](packages/understory-labels) | Data + Python | The labeled disturbance-event library: versioned schema, contribution path, validation tooling. CC-BY 4.0. |
| [`packages/understory-perf`](packages/understory-perf) | Python | Load and latency harness: how many AOIs the pipeline can carry before it falls behind NISAR's 12-day cycle, and where it breaks. |
| [`benchmarks/`](benchmarks) | Config | Benchmark configurations per geography — `sierra-madre-t99` is the paper's primary AOI; Amazon configs are staged for future work. Each runs end-to-end from a single command. |
| [`apps/viewer`](apps/viewer) | TypeScript | Web viewer for alerts and benchmark reports — triage queue, map, and the kill-criteria table, rendered from real pipeline output. |
| [`docs/METHODOLOGY.md`](docs/METHODOLOGY.md) | — | The versioned methodology document. For a benchmark project, the method is the citable artifact. |
| [`docs/ROADMAP.md`](docs/ROADMAP.md) | — | Honest next steps toward a published real-data benchmark. |
| [`docs/PRODUCT_STRATEGY.md`](docs/PRODUCT_STRATEGY.md) | — | Researched NISAR opportunity map and boundaries between reusable infrastructure and new science. |
| [`docs/OPERATIONS.md`](docs/OPERATIONS.md) | — | Supported operator workflow, output contracts, and current production gaps. |
| [`docs/PERFORMANCE.md`](docs/PERFORMANCE.md) | — | Measured capacity: what the pipeline reliably handles, and the scaling path beyond it. |

## Quickstart

Python (requires [uv](https://docs.astral.sh/uv/)):

```bash
uv sync                      # install all workspace packages + dev deps
uv run pytest                # run all Python tests
uv run ruff check .          # lint
```

TypeScript (requires [Bun](https://bun.sh/) — the workspace is Bun, not pnpm):

```bash
bun install
bun run lint && bun run typecheck && bun test
bun run --filter '@understory/viewer' dev   # the viewer, on :5173
```

Run the toy benchmark end-to-end (synthetic miniature data — no credentials, no network):

```bash
make toy-bench
# generates the toy coherence stack, runs the v0 detector against it,
# scores against the fixture labels, and asserts the expected report
```

Running a real benchmark requires NASA Earthdata credentials for ASF data access — see [`docs/DATA_ACCESS.md`](docs/DATA_ACCESS.md).

For a production-shaped workflow, use the unified command surface:

```bash
uv run understory doctor
uv run understory inventory benchmarks/amazon-para/aoi.yaml --tier provisional
uv run understory build-stack benchmarks/amazon-para/aoi.yaml --out data/scratch/para.zarr
uv run understory run benchmarks/toy/config.yaml
```

Inventory and diagnostics support `--json` for automation. See the
[`operator guide`](docs/OPERATIONS.md) for the complete real-data path.

Check capacity (no credentials, no network — stacks are synthesized at real NISAR dimensions):

```bash
make load-test        # a 12-day cycle's work for 6 AOIs, arriving as a burst
make load-test-full   # every scenario, including the 20 m one that does not fit
```

Exit status is the ship / no-ship call. Capacity measured on synthetic stacks (not detection results): [`docs/PERFORMANCE.md`](docs/PERFORMANCE.md).

## Run it on real NISAR data (your own computer)

Real NISAR data needs a free NASA Earthdata login, and the download runs
wherever you start it. One script does the first real check: it finds
12-day NISAR pairs over one of the public-coherence sites, builds a
coherence stack and compares L-band forest coherence with the C-band
results and the paper's L-band prediction. It reads your login from
`~/.netrc` and never asks for, prints or stores a password.

1. Make a free account at <https://urs.earthdata.nasa.gov/>.
2. Put your login in `~/.netrc` and make it private:
   `machine urs.earthdata.nasa.gov login <username> password <password>`, then
   `chmod 600 ~/.netrc`.
3. Install [uv](https://docs.astral.sh/uv/), then
   `git clone https://github.com/VaishGajaraj/Understory-AI.git && cd Understory-AI && uv sync`.
4. Run `scripts/nisar_first_look.sh oregon-coast-range` (any site in
   `understory-lband aoi --help` works; `TIER=provisional` reads June to
   October 2026).
5. Share `results/nisar/<site>.json` and `data/nisar/<site>/inventory.txt`.
   Neither holds credentials. The downloaded granules stay in
   `data/nisar/<site>/granules`, which git ignores.

## Design principles

- **Benchmark first.** Precision/recall against external ground truth, detection lead over optical alerts, minimum detectable event size, and an honest failure analysis. Published tables are generated by the scoring harness, never hand-assembled.
- **Kill criteria as code.** The go/no-go thresholds live in `understory_detect.kill_criteria` and every benchmark report embeds its verdict — PASS, FAIL, or INSUFFICIENT_DATA on real data. A synthetic run gives no verdict: its criteria report SYNTHETIC, because synthetic data cannot pass or fail a kill criterion.
- **Honest confidence.** Every report carries a calibration table, and the target is that of detections emitted at ~0.8 score, ~80% should confirm. Calibration has not yet been measured on real data. Overconfidence costs a partner a wasted field trip and is treated as a defect.
- **Legible before clever.** v0 is statistical baselines plus persistence, clustering, and geometry filters. ML enters at v1 only if the benchmark shows it beats the filters.
- **No application layer without a named user. No feature in core that only one application needs.**
- **Open data outlives pipelines.** The label library is versioned and governed separately from code.
- **Civilian, terrain-not-people, conservative by default** — see [docs/GOVERNANCE.md](docs/GOVERNANCE.md).

## Success and kill criteria

Stated before building: the signal is worth pursuing if precision against external ground truth reaches ≥70% at operationally useful recall, events ≤2 ha are detectable, and median detection lead over optical alerts in cloudy-season tropics is ≥21 days. If the numbers land short, the failure analysis gets published anyway.

Every benchmark run also emits a QGIS-loadable `*-alerts.geojson` next to its report — the delivery format field partners already use.

## Licensing

- Code: [Apache 2.0](LICENSE)
- Label dataset (`packages/understory-labels/data`): [CC-BY 4.0](packages/understory-labels/LICENSE)

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Decisions happen in public issues. Label contributions have a documented review standard — see [`packages/understory-labels/CONTRIBUTING.md`](packages/understory-labels/CONTRIBUTING.md).
