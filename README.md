# Understory

[![check](https://github.com/VaishGajaraj/Understory-AI/actions/workflows/check.yml/badge.svg)](https://github.com/VaishGajaraj/Understory-AI/actions/workflows/check.yml)

**Can a radar satellite spot forest being cut, even through cloud? Understory tests that on free public data.**

## What this is, from the start

Forests are being cut, and many people need to know where and when: governments
enforcing forest laws, companies that must prove their cocoa, coffee, soy, beef,
palm oil or wood did not come from newly cleared land, and conservation groups.

Most forest monitoring uses camera satellites. They cannot see through cloud,
which covers tropical forests for much of the year. Radar satellites can. A radar
satellite sends microwaves down and records what bounces back, day or night,
through cloud.

One radar measurement is called **coherence**: how alike two radar images of the
same spot look when taken days apart (0 = nothing alike, 1 = identical). Leaves
and branches move, so a forest scores low. When the trees are cut, the ground is
often stiller, so the score can change. Understory asks whether that change is a
reliable sign of clearing.

The target is NISAR, a NASA and Indian (ISRO) radar satellite. Its longer
L-band waves (about 24 cm) reach further through leaves than older radars, so it
may also see logging roads and skid trails under the canopy. That is an idea being
tested, not a result. Nothing has been measured on NISAR data yet.

What has been measured: 75 studies on real, free data from the European
Sentinel-1 radar (shorter C-band waves) over twelve forests, checked against the
University of Maryland's yearly map of where trees were lost. The write-up is
[docs/WHITEPAPER.md](docs/WHITEPAPER.md) section 4, and every number comes from a
file in [results/public-coherence/](results/public-coherence/README.md). The first
surprise: in closed forest, coherence is already near its lowest possible value,
and clearing *raised* it rather than lowering it. Small made-up scenes are used only
to test that the code works; they are never used as evidence.

The project's one question:

> **Can NISAR L-band coherence detect documented forest degradation events — how early, at what minimum event size, and at what false-alarm rate?**

Nobody knows the answer on real NISAR data yet. We will publish it, good or bad.

**Research comes first.** The near-term goal is one paper, aimed at the journal
IEEE JSTARS (plan and checkpoints in [docs/RESEARCH.md](docs/RESEARCH.md)). The
lasting parts are a method for telling human-made clearing apart from natural
changes in coherence, an open library of known clearing events, and results anyone
can re-run. If you use the benchmark, code or labels, cite it with
[CITATION.cff](CITATION.cff).

Where to read next:

- [docs/WHITEPAPER.md](docs/WHITEPAPER.md): the working paper. What the code does,
  every result so far (all from real, public data), and what it is useful for.
- [docs/PILOT_EUDR.md](docs/PILOT_EUDR.md): a report for one kind of buyer. The EU
  Deforestation Regulation, which applies from 30 December 2026, bars products grown
  on land cleared after 2020. The report says what a radar check of the cut-off year
  adds when EU importers screen farm plots, and where it does not help.
  `understory-screen-plots` runs that check on a buyer's own plot file and writes one
  sheet per plot.
- [docs/CLEARING_PATCHES.md](docs/CLEARING_PATCHES.md): for researchers studying
  forest loss in Central America. Which patches of clearing the radar catches, by
  size, distance to older clearing and season.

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

- **Measure first.** Score every method against an outside answer key: how much
  real clearing it finds, how many false alarms it raises, how many days it beats
  camera-based alerts by, and the smallest clearing it can see. Write up the
  failures too. Published tables are made by the scoring code, never by hand.
- **Pass/fail rules written as code.** The go/no-go limits live in
  `understory_detect.kill_criteria`, and every benchmark report includes its
  verdict: PASS, FAIL, or INSUFFICIENT_DATA on real data. A run on made-up data
  reports SYNTHETIC instead, because made-up data cannot pass or fail.
- **Honest confidence.** Every report includes a calibration table. The goal: of
  alerts given a score of ~0.8, ~80% should turn out real. This has not yet been
  measured on real data. Overconfidence can send a partner on a wasted field trip,
  so it counts as a bug.
- **Simple before clever.** Version 0 uses plain statistics plus filters for how
  long a change lasts, how many cells it covers and its shape. Machine learning
  comes in at version 1 only if the benchmark shows it beats the filters.
- **No add-on product without a named user. No feature in the core code that only one product needs.**
- **Open data outlives code.** The label library has its own versions and rules,
  separate from the code.
- **Civilian use only, about land not people, cautious by default.** See
  [docs/GOVERNANCE.md](docs/GOVERNANCE.md).

## Success and kill criteria

Set before building: the idea is worth pursuing if, against an outside answer
key, at least 70% of its alerts are real at a useful catch rate, clearings of
2 ha or less can be seen, and in cloudy tropical seasons it beats camera-based
alerts by a median of at least 21 days. A rule passes or fails only when the
result is clear of its line even allowing for chance, so a few lucky matches
cannot pass it. If it falls short,
the failure analysis is published anyway.

Every benchmark run also writes a `*-alerts.geojson` file next to its report, a map
file that the free QGIS mapping program opens and field partners already use.

## Licensing

- Code: [Apache 2.0](LICENSE)
- Label dataset (`packages/understory-labels/data`): [CC-BY 4.0](packages/understory-labels/LICENSE)

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Decisions happen in public issues. Label contributions have a documented review standard — see [`packages/understory-labels/CONTRIBUTING.md`](packages/understory-labels/CONTRIBUTING.md).
