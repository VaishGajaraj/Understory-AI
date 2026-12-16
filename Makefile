# Uniform verbs across the whole monorepo (Python + TypeScript).
# CI runs `make check`; muscle memory is identical in every repo.

.PHONY: fmt lint typecheck test check py-fmt py-lint py-typecheck py-test ts-fmt ts-lint ts-typecheck ts-test toy-bench geometry-bench reference-bench injection-bench load-test load-test-full measure-memory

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
		$(GEOMETRY)/control-v0.yaml $(GEOMETRY)/control-v1.yaml \
		--out $(GEOMETRY)/reports/comparison.json
	uv run python scripts/assert_geometry_comparison.py $(GEOMETRY)/reports/comparison.json

# v1-physics vs OPERA DIST-ALERT-S1 replayed as a detector, on the same labels.
# The DIST archive is a synthetic fixture with known answers.
REFERENCE := benchmarks/synthetic-reference
INJECTION := benchmarks/synthetic-injection
reference-bench:
	uv run python scripts/make_reference_bench.py
	uv run understory-compare $(REFERENCE)/v1.yaml $(REFERENCE)/opera-s1.yaml \
		--out $(REFERENCE)/reports/comparison.json
	uv run python scripts/assert_reference_comparison.py $(REFERENCE)/reports/comparison.json

injection-bench:
	uv run python scripts/make_injection_stack.py
	uv run understory-inject $(INJECTION)/config.yaml
	uv run python scripts/assert_injection_report.py $(INJECTION)/reports/injection.json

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
