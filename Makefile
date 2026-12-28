# Uniform verbs across the whole monorepo (Python + TypeScript).
# CI runs `make check`; muscle memory is identical in every repo.

.PHONY: fmt lint typecheck test check py-fmt py-lint py-typecheck py-test ts-fmt ts-lint ts-typecheck ts-test toy-bench geometry-bench reference-bench injection-bench priors-bench paper load-test load-test-full measure-memory public-coherence gain-bench

fmt: py-fmt ts-fmt
lint: py-lint ts-lint
typecheck: py-typecheck ts-typecheck
test: py-test ts-test
check: lint typecheck test

# --- Python (uv workspace) ---
py-fmt:
	uv run ruff format .

py-lint:
	uv run ruff check .
	uv run lint-imports

py-typecheck:
	uv run pyright

py-test:
	uv run pytest

# --- TypeScript (bun workspace) ---
ts-fmt:
	bun run fmt

ts-lint:
	bun run lint

ts-typecheck:
	bun run typecheck

ts-test:
	bun test

# --- Project ---
toy-bench:
	uv run python scripts/make_toy_stack.py
	uv run understory-bench benchmarks/toy/config.yaml
	uv run python scripts/assert_toy_report.py benchmarks/toy/reports/toy.json

# v0 vs v1-physics on a missed acquisition + baseline excursion, and on a
# clean control orbit. Synthetic: scaffolding, not claims.
GEOMETRY = benchmarks/synthetic-geometry
geometry-bench:
	uv run python scripts/make_geometry_bench.py
	uv run understory-compare $(GEOMETRY)/stress-v0.yaml $(GEOMETRY)/stress-v1.yaml \
		$(GEOMETRY)/stress-v1-both.yaml \
		$(GEOMETRY)/control-v0.yaml $(GEOMETRY)/control-v1.yaml \
		--out $(GEOMETRY)/reports/comparison.json
	uv run python scripts/assert_geometry_comparison.py $(GEOMETRY)/reports/comparison.json
	uv run understory-evidence $(GEOMETRY)/data/stress.zarr --aoi $(GEOMETRY)/aoi.yaml \
		--polygons $(GEOMETRY)/data/stress-labels.geojson \
		--out $(GEOMETRY)/reports/evidence-stress.json --csv $(GEOMETRY)/reports/evidence-stress.csv

# v1-physics vs OPERA DIST-ALERT-S1 replayed as a detector, on the same labels.
# The DIST archive is a synthetic fixture with known answers.
REFERENCE := benchmarks/synthetic-reference
INJECTION := benchmarks/synthetic-injection
PRIORS := benchmarks/synthetic-priors
reference-bench:
	uv run python scripts/make_reference_bench.py
	uv run understory-compare $(REFERENCE)/v1.yaml $(REFERENCE)/opera-s1.yaml \
		--out $(REFERENCE)/reports/comparison.json
	uv run python scripts/assert_reference_comparison.py $(REFERENCE)/reports/comparison.json

injection-bench:
	uv run python scripts/make_injection_stack.py
	uv run understory-inject $(INJECTION)/config.yaml
	uv run python scripts/assert_injection_report.py $(INJECTION)/reports/injection.json

# Re-fit priors on a forest the built-in priors get wrong, then score v1 both ways.
priors-bench:
	uv run python scripts/make_priors_bench.py
	uv run understory-priors fit $(PRIORS)/data/slow-forest.zarr --aoi $(PRIORS)/aoi.yaml \
		--version synthetic-slow-forest --out $(PRIORS)/data/fitted-priors.yaml
	uv run understory-compare $(PRIORS)/v1-builtin.yaml $(PRIORS)/v1-fitted.yaml \
		--out $(PRIORS)/reports/comparison.json
	uv run python scripts/assert_priors_bench.py $(PRIORS)

# Paper figures and Croissant metadata, drawn only from the reports the
# benches above wrote. Run after them; --require-all fails on a missing report.
# Loss-only vs two-sided v1-physics on clearings that raise coherence, at
# levels measured from real Sentinel-1 data. The scene is synthetic.
GAIN := benchmarks/synthetic-gain
gain-bench:
	uv run python scripts/make_gain_bench.py
	uv run understory-compare $(GAIN)/gain-loss.yaml $(GAIN)/gain-both.yaml \
		--out $(GAIN)/reports/comparison.json
	uv run python scripts/assert_gain_comparison.py $(GAIN)/reports/comparison.json

# Real C-band coherence by land cover and forest-loss history. Reads public
# cloud-optimised GeoTIFFs over HTTPS; no sign-in. Not run in CI.
public-coherence:
	uv run understory-public-coherence --out-dir results/public-coherence
	uv run understory-public-transfer --season fall --out results/public-coherence/transfer-fall.json
	uv run understory-public-transfer --season summer --out results/public-coherence/transfer-summer.json
	uv run understory-public-transfer --sites all --season fall --out results/public-coherence/transfer-all-fall.json
	uv run understory-public-transfer --sites all --season summer --out results/public-coherence/transfer-all-summer.json
	uv run understory-public-summary --dir results/public-coherence
	uv run understory-line-reading --dir results/public-coherence
	uv run understory-season-watch --dir results/public-coherence
	uv run understory-local-calibration --dir results/public-coherence
	uv run understory-edge-threshold --dir results/public-coherence
	uv run understory-frontier --dir results/public-coherence
	uv run understory-held-out --dir results/public-coherence
	uv run understory-matched-calibration --dir results/public-coherence
	uv run understory-sequential-calibration --dir results/public-coherence
	uv run understory-two-signal-watch --dir results/public-coherence
	uv run understory-two-signal-held-out --dir results/public-coherence
	uv run understory-two-signal-sequential --dir results/public-coherence
	uv run understory-miss-anatomy --dir results/public-coherence
	uv run understory-clearing-persistence --dir results/public-coherence
	uv run understory-alert-anatomy --dir results/public-coherence
	uv run understory-harvest-age --dir results/public-coherence
	uv run understory-patch-filter --dir results/public-coherence
	uv run understory-alert-sorting --dir results/public-coherence
	uv run understory-cell-size --dir results/public-coherence
	uv run understory-loss-area --dir results/public-coherence
	uv run understory-grow-alerts --dir results/public-coherence
	uv run understory-clean-up-choice --dir results/public-coherence
	uv run understory-label-free-choice --dir results/public-coherence
	uv run understory-repeat-interval --dir results/public-coherence
	uv run understory-block-bootstrap --dir results/public-coherence
	uv run understory-decay-signal --dir results/public-coherence
	uv run understory-signal-choice --dir results/public-coherence
	uv run understory-cband-priors --dir results/public-coherence
	uv run understory-finding-ranges --dir results/public-coherence
	uv run understory-operating-points --dir results/public-coherence
	uv run understory-tile-alert-rates --dir results/public-coherence
	uv run understory-self-set-rates --dir results/public-coherence
	uv run understory-forecast-budget --dir results/public-coherence
	uv run understory-label-budget --dir results/public-coherence
	uv run understory-standing-labels --dir results/public-coherence
	uv run understory-distant-labels --dir results/public-coherence
	uv run understory-label-audit --dir results/public-coherence
	uv run understory-audit-sensitivity --dir results/public-coherence
	uv run understory-later-clearing --dir results/public-coherence
	uv run understory-dating-lag --dir results/public-coherence
	uv run understory-false-alarm-hotspots --dir results/public-coherence
	uv run understory-hotspot-cover --dir results/public-coherence
	uv run understory-agreed-forest-watch --dir results/public-coherence
	uv run understory-radar-forest-mask --dir results/public-coherence
	uv run understory-mask-warning --dir results/public-coherence
	uv run understory-mask-label-check --dir results/public-coherence
	uv run understory-woodland-watch --dir results/public-coherence
	uv run understory-terrain-watch --dir results/public-coherence
	uv run understory-coherence-floor --dir results/public-coherence
	uv run understory-confirm-watch --dir results/public-coherence
	uv run understory-decay-grade --dir results/public-coherence
	uv run understory-decay-grade-new-sites --dir results/public-coherence
	uv run understory-watch-new-sites --dir results/public-coherence
	uv run understory-precision-forecast --dir results/public-coherence
	uv run understory-edge-watch --dir results/public-coherence
	uv run understory-grade-vs-budget --dir results/public-coherence
	uv run understory-cloud-audit --dir results/public-coherence
	uv run understory-optical-wait --dir results/public-coherence
	uv run understory-plot-watch --dir results/public-coherence
	uv run understory-hidden-alerts --dir results/public-coherence
	uv run understory-scene-check --dir results/public-coherence
	uv run understory-combined-grade --dir results/public-coherence
	uv run understory-grade-choice --dir results/public-coherence
	uv run understory-next-year-look --dir results/public-coherence
	uv run understory-season-window --dir results/public-coherence
	uv run understory-optical-labels --dir results/public-coherence
	uv run understory-disputed-clearing --dir results/public-coherence
	uv run understory-optical-label-sensitivity --dir results/public-coherence
	uv run understory-false-alarm-looks --dir results/public-coherence
	uv run understory-clearing-patches --dir results/public-coherence
	uv run understory-clearing-timing --dir results/public-coherence
	uv run understory-radar-contrast --dir results/public-coherence
	uv run understory-patch-cover --dir results/public-coherence
	uv run understory-pilot-report --dir results/public-coherence

paper:
	uv run understory-paper figures --benchmarks benchmarks --out paper/figures --require-all
	uv run understory-paper croissant --benchmarks benchmarks --out paper/croissant.json
	@# The whitepaper embeds the real-data figure; it must match what the reports draw.
	cmp paper/figures/real-clearing-coherence.svg docs/figures/real-clearing-coherence.svg
	cmp paper/figures/real-partial-clearing.svg docs/figures/real-partial-clearing.svg
	cmp paper/figures/real-threshold-choice.svg docs/figures/real-threshold-choice.svg
	cmp paper/figures/real-two-signal.svg docs/figures/real-two-signal.svg
	cmp paper/figures/real-clearing-persistence.svg docs/figures/real-clearing-persistence.svg
	cmp paper/figures/real-alert-share.svg docs/figures/real-alert-share.svg
	cmp paper/figures/real-patch-filter.svg docs/figures/real-patch-filter.svg
	cmp paper/figures/real-cell-size.svg docs/figures/real-cell-size.svg
	cmp paper/figures/real-operating-points.svg docs/figures/real-operating-points.svg
	cmp paper/figures/real-label-timing.svg docs/figures/real-label-timing.svg
	cmp paper/figures/real-label-audit.svg docs/figures/real-label-audit.svg
	cmp paper/figures/real-dating-lag.svg docs/figures/real-dating-lag.svg

# --- Load and capacity ---
# Exit status is the ship / no-ship call: 0 when every SLO passes, 1 otherwise.

SCENARIOS = packages/understory-perf/scenarios

# The burst scenario is the one that matters most and the cheapest to run.
load-test:
	uv run understory-load $(SCENARIOS)/cycle-burst.yaml

# Every scenario, including fine-posting, which is expected to fail its SLOs
# on a single node — that failure is the documented finding, not a regression.
load-test-full:
	uv run understory-load $(SCENARIOS)/steady-cycle.yaml
	uv run understory-load $(SCENARIOS)/cycle-burst.yaml
	uv run understory-load $(SCENARIOS)/reprocess-backlog.yaml
	-uv run understory-load $(SCENARIOS)/fine-posting.yaml

# Recalibrate understory_core.tiling.BASELINE_MEMORY_FACTOR after touching the
# baseline. Fails if the configured budget has become an under-estimate.
measure-memory:
	uv run python scripts/measure_baseline_memory.py
