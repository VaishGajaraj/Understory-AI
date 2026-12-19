# Operator guide

This is the supported way to go from a fresh copy of the code to an Understory run that others can
repeat.

## 1. Install

```bash
git clone https://github.com/VaishGajaraj/Understory-AI.git
cd Understory-AI
uv sync
```

## 2. Check the environment

The check runs on your machine. It does not contact NASA or print your login details.

```bash
uv run understory doctor
uv run understory doctor --require-earthdata --json
```

You need an Earthdata login to download data, but not to list what the archive holds. See
[`DATA_ACCESS.md`](DATA_ACCESS.md).

## 3. List coverage for an AOI

An AOI is an area of interest: the patch of land you want to watch.

```bash
uv run understory inventory benchmarks/amazon-para/aoi.yaml \
  --tier provisional --start 2026-06-17
```

The `*` marks the longest current series of 12-day image pairs. It is a suggestion, not a decision
for your experiment. Before a benchmark run, fix its track, frame, direction, tier, resolution,
polarization and date window and do not change them. For scripts, add `--json`; the output format is
schema version `1`.

## 4. Build a fixed stack

A stack is the series of image pairs for one AOI, lined up on one grid.

```bash
uv run understory build-stack benchmarks/amazon-para/aoi.yaml \
  --tier provisional --resolution-m 20 --polarization HH \
  --track <track> --frame <frame> \
  --out data/scratch/amazon-para.zarr
```

Use `--min-pairs 1` only for a quick engineering check that things run. It is not a benchmark.

## 5. Run the benchmark

```bash
uv run understory run benchmarks/amazon-para/config.yaml
```

Each run writes:

- a JSON report with a versioned record of the run;
- a Markdown copy made from the same report;
- a GeoJSON alert layer for QGIS and other standard map tools.

Each file is written in one step, so a crash never leaves a half-written file. A report records the
settings hash, application, software version, time made, and whatever is known about where the stack
came from.

## 5b. Watch an AOI for new data

```
uv run understory-watch benchmarks/amazon-para/aoi.yaml --fail-on-new
```

It keeps one JSON state file per (AOI, tier) under `.understory/`. Exit 0 = nothing
new; exit 10 = new 12-day pairs appeared. The first run only records what exists, so
it never returns 10. To schedule it, run it daily with `--fail-on-new` and alert on
exit 10: that is the signal to rebuild the stack and rerun detection. Granules that
cover the same pair in slightly different ways are counted once, so watch,
inventory and build agree.

## 5c. Runs in a container

```
docker build -t understory .
docker run -v $PWD/benchmarks:/app/benchmarks -v ~/.netrc:/root/.netrc:ro \
    understory understory-bench benchmarks/toy/config.yaml
```

Your login file is attached when the container starts; nothing secret is stored in
the image. CI (the automatic tests) builds the image and does a quick run of it on
every push.

## 6. Automate safely

- Treat exit code `0` as success and `2` as a mistake by the operator or in the settings.
- Use `--json` for inventory and checks; do not read the table meant for people.
- Give each run its own output folder.
- Keep the config, report, alert layer, stack details and label release together.
- Never mix BETA and PROVISIONAL images in one series.
- Never report a quick engineering check as a benchmark result.

## What is still missing for production

- Downloads resume where they stopped, check sizes against the catalog and MD5 values where given,
  and record finished granules in a lasting SQLite list. The archive does not always publish a
  checksum, so `checksum_verified=false` stays as a stated value in the record of where
  the data came from.
- Stack building adds one pair at a time. It can resume only if the fixed frame, tier, chosen layer
  and the dates already saved still match.
- The local viewer lets you read reports and sort alerts, but there is no shared review store, job
  queue, hosted API, login system or operations dashboard.
- Alert review states and real labels kept aside for testing are not finished yet.
- No final result has used validated NISAR products yet.

These are stated conditions for release, not hidden limits. See
[`PRODUCT_STRATEGY.md`](PRODUCT_STRATEGY.md) and [`ROADMAP.md`](ROADMAP.md).
