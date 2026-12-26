---
name: verify-viewer
description: Checks Understory's map page and plot page in a real browser by using them as a person would. Use after any change to apps/viewer, or when someone reports that either page is broken.
---

# Verify the viewer

`apps/viewer` has two pages. The **map page** (`/`) shows one benchmark run's
alerts. The **plot page** (`/?screen=<file>`) shows a buyer's plots after
screening. Unit tests cover the logic; this check covers what only a browser can
show: that the maps draw, and that clicks, keys, reloads and downloads work.

## Launch

From the repository root, once per checkout:

```sh
uv sync && bun install --frozen-lockfile
make toy-bench reference-bench        # writes the map page's data, a few seconds
```

The check starts its own copy of the dev server on port 5199 (change it with
`PORT`), waits until the page itself answers, and stops it at the end. A dev
server you already have on 5173 is left alone.

It needs Google Chrome on the machine. **No Chrome? Push the branch.** The
`browser` job in `.github/workflows/check.yml` runs the same commands on GitHub,
where Chrome is already installed, and keeps the pictures as `viewer-pictures`.

## Doctor

If the check stops before its first step:

- `missing /benchmarks/...`: run the `make` line above.
- `port 5199 is in use`: another copy is running, maybe from a run that was killed.
  Stop it, or set another `PORT`.
- `the dev server stopped`: the reason is printed just above it.
- `Chromium distribution 'chrome' is not found`: this machine has no Chrome; see
  Launch.

To look at one page by hand, run `bun run dev` in `apps/viewer`.

## Drive

```sh
cd apps/viewer
bun run check:browser                 # both pages
bun run check:browser --only 'plot page'      # or 'map page', or any step's name
```

One line per step, `PASS` or `FAIL` with the reason; exit status 1 if any failed.
The steps are listed per feature in [features/](features/README.md). To add one,
add an `open('...', ...)` block to `e2e/check.ts`, and read the expected value
from the data file rather than typing it in.

Find things by what the page already offers: `[data-plot="<id>"]`,
`[data-select="<id>"]`, `[data-tone]`, `[data-filter]`, `[data-triage]`. The map is
one drawing with nothing inside to select, so the check works out where a shape
should be and requires the mouse to turn into a hand there before it clicks.

## Evidence

`data/scratch/viewer-check/evidence/` holds one picture per step, taken as the step
ended, and the server's log. Each run replaces it. A pass means the real page was
used in the real way: no step calls the app's own functions to change the page.

The maps in the pictures have no satellite images behind them. The check refuses
every request to another server, because a slow one would fail a working page.

## Prove the check still works

```sh
cd apps/viewer && bun run e2e/prove.ts
```

It checks that the steps pass, then breaks the viewer on purpose, one way at a time,
and requires the matching step to fail. It refuses to run if `apps/viewer/src` has
uncommitted changes, and puts the file back after each break. If it is killed halfway, run
`git checkout apps/viewer/src`.

## Data

- **Plot page: real.** `apps/viewer/e2e/plots/` holds outlines traced from real
  patches of tree loss in Pará, Brazil, and the screener's real answers for them.
  Four more are points picked by hand, one of them outside the area the screener covers.
  All are places, not farms. `scripts/make_viewer_check_plots.py` says how to
  rebuild them; do that if the screener's output format changes.
- **Map page: made up.** No real NISAR run exists yet, so it uses the test
  benchmarks' invented scenes. They exercise the page. Never quote them as results.

## Cleanup

The check closes its browser and server itself. Pictures stay until the next run.
