# Understory viewer

A web map with two views of **one benchmark run** (one run of the standard test): a list for sorting
the alerts (the triage queue) with a map, and a page showing the benchmark report. Plain TypeScript +
[maplibre-gl], bundled with `bun build`. No React: the app mostly reads, and it redraws from its
state on every change.

Everything on screen comes from files the pipeline wrote. There is no test data, no demo
detections and no made-up curves in `src/`.

## Run it against a real benchmark

```sh
make toy-bench                      # writes benchmarks/toy/reports/toy.json + toy-alerts.geojson
bun run --filter '@understory/viewer' dev      # http://localhost:5173
```

The dev server (`dev-server.ts`) bundles the app and also serves the repository read-only, so the
browser can fetch the run's own output. By default the viewer loads:

| source | default |
| --- | --- |
| report JSON | `/benchmarks/toy/reports/toy.json` |
| alert GeoJSON | `<benchmark>-alerts.geojson` beside the report |
| label collection | `/packages/understory-labels/data/events/toy-fixtures.geojson` |
| AOI (area of interest) outline | none |

Change any of them with query parameters: `?report=…&alerts=…&labels=…&aoi=…`. For example,
once the Pará benchmark has run:

```
http://localhost:5173/?report=/benchmarks/amazon-para/reports/amazon-para.json&labels=/packages/understory-labels/data/events/amazon-para-imazon.geojson
```

A production build goes to `dist/`:

```sh
bun run --filter '@understory/viewer' build
```

`dist/` expects the report, alerts and labels at the paths above. Serve it from the repository
root, or pass full URLs in the query string.

If a file or a required field is missing, the app shows an error panel naming the file and the
field, not a screen that looks fine but is wrong. Benchmark tools that quietly fill in a missing
number are broken.

## Review a plot screen

The viewer also opens the output of `understory-screen-plots`, for a reviewer
checking a buyer's plots of land:

```sh
uv run understory-screen-plots plots.geojson --out data/scratch/screen
bun run --filter '@understory/viewer' dev
# http://localhost:5173/?screen=/data/scratch/screen/plots.geojson
```

It shows the plots on the map, coloured by what a reviewer should do next
(check first, radar only, change seen, no change, not screened). A list puts the
plots to check first at the top, with a filter for each group. The selected
plot's sheet shows its status, the next step in plain words, the radar and
Sentinel-2 (camera satellite) facts, and its Hansen tree loss by year band, with
loss after 2020 in red. Hansen is the University of Maryland's yearly map of
where trees were lost. A missing field in the file is an error naming the plot
and the field.

For a long list, type part of a plot id in the search box, and use the up and
down arrow keys (or `j` and `k`) to move between plots. Once you pick a plot, the
address bar keeps `&plot=<id>`, so a link opens on the same plot. Until then the
address has no plot, so a reload or a shared link still opens on all plots. If the server has them, the
header links to the screener's printable report (`plots.html`) and CSV
(`plots.csv`) next to the file. The dev server serves those two names and no
other CSV or HTML, and sends the report with a sandbox rule so no script in it
runs. While the map has focus, the arrow keys move the map.

Git ignores `data/scratch/` on purpose: a screen holds the buyer's own plot
outlines, so keep it out of the repository.

## What the viewer computes itself

- **Matching detections to labels** (`src/triage.ts`) copies `understory_detect.scoring.match_detections`.
  Each detection gets at most one label and each label at most one detection. Highest score goes
  first and takes the label with the nearest centre, within the distance and time limits
  **recorded in the report**. Confirmed labels are matched first, so the matches equal the
  report's true positives (correct detections). Leftover detections are then offered the other
  labels; that is how an alert gets matched to a checked false alarm.
- **Status**: a detection takes the status of the label it matched (confirmed / rejected);
  otherwise it is a candidate. Confirm/Reject in the inspector (or `c` / `x`) changes this on your
  machine only. The marks are saved in this browser's local storage for that report, detector and
  run only. A report with no run time is identified by its file date; with neither, marks are not
  saved, and the queue says so. The queue's "clear" link removes them after asking. Adding a
  decision to the label library takes a reviewed pull request against `packages/understory-labels`,
  never a click here. The arrow keys (or `j` / `k`) move through the queue from the page or the
  queue; the map keeps them for moving the map.
- **Centroid Δ (distance between centres), latency (delay), lead over optical (camera) alerts** are
  worked out from the matched label with the same maths as the Python code (`_distance_m`,
  differences in whole dates).
- **Cross-checks** that the three files describe one run. The report and alerts must have the same
  detection ids. This matters because `?labels=` accepts anything, and the wrong label file makes
  the Alerts tab say "no matching label" while the Report tab shows a true positive.
  - Newer reports record a fingerprint (SHA-256) of the label file the run read
    (`run.input_sha256.labels`). The viewer takes the same fingerprint of the file it loaded. If
    they match, it is the same file, byte for byte. If not, the file is refused by name.
  - A run only scores labels its area and dates could match, and records how many it left out
    (`run.labels_in_scope`). So a label file can hold more labels than the report counts, and
    that is not an error.
  - With no fingerprint to compare (an older report, or a browser page that is not https or
    localhost, where hashing is not offered), the viewer falls back to counts: `n_events`,
    `n_events_with_optical_record`, and which `recall_by_area_ha` bins exist. When the run left
    labels out, only the file's total label count can be compared. A different file with the
    same counts still passes, and the strip under the header says so.
- **Export** writes `<benchmark>-alerts.geojson` in the pipeline's own format
  (`cli.detections_to_geojson`): snake_case properties, highest score first, the same
  `properties` block for the whole collection, plus two fields the viewer adds: `triage_status` and
  `matched_label_id`.

## Fields the pipeline does not write (shown honestly, never made up)

| design element | status |
| --- | --- |
| coherence sparkline (small line chart) | **Degraded.** No detector writes a time series for each detection, so the panel says so. If a report ever has `coherence_series` on a detection, the chart plots that series, and only that series. |
| baseline band on the sparkline | **Absent.** The detector's baseline is a rolling median + scaled MAD (a robust measure of spread) over a trailing window, with `anomaly_sigma` from the benchmark config (`understory_detect/baseline.py`). The report holds none of it. The chart draws no threshold line and no ±σ band, because working either out from the plotted points would show a decision rule that never ran. |
| linearity | **Conditional.** Worked out in `understory_detect.events`, then dropped before `Detection`. The inspector tile shows only when the field is there. |
| run history | **Degraded.** There is no list of runs: each benchmark has one report path, overwritten each time. The table shows the loaded run and says why it is alone. |
| run timestamp | **Degraded.** The report records none; the viewer shows the report file's `Last-Modified` time. |
| AOI outline | **Degraded.** The report does not hold the AOI, and the AOI files are YAML. Without `?aoi=<geojson>` the map zooms to the data and the caption says the outline is missing. |
| event counts per size group | **Absent.** `recall_by_area_ha` holds only rates, so the bars show recall (share of real events found) without an `n`. |
| lead vs optical, centroid Δ | **Computed** from the report and the label library (see above). |

Worth fixing in the pipeline, most useful to this app first: put the AOI shape, the run time and
the label collection path into the report; keep `linearity` through to `Detection`; write event
counts for each size group next to `recall_by_area_ha`.

## Layout

```
index.html          entry; IBM Plex from Google Fonts
dev-server.ts       bundles the app, serves the repo read-only
src/types.ts        mirrors of the Python contracts (report, verdict, labels, alerts)
src/data.ts         fetch + parse + validate; the only place snake_case is mapped
src/triage.ts       pure matching / status / queue logic — no DOM, unit-tested
src/triage-store.ts triage marks kept per report in local storage
src/map.ts          MapLibre layers, ported from the prototype
src/alerts-view.ts  triage queue, map furniture, inspector
src/report-view.ts  the benchmark report
src/app.ts          shell, state, event delegation
src/app.css         the visual spec as a real stylesheet
design/             the design source of truth (understory-viewer.dc.html)
```

`design/understory-viewer.dc.html` is the master design for colour, type and layout. It has fake
sample data built in: treat its numbers as examples only, and its pixels as the spec.

It is an export from Claude Design, not a page that runs on its own. It needs a `support.js` runtime
to read its `<x-dc>` elements and `{{ }}` bindings, and that runtime is not included here. Opened
in a browser, it shows plain unstyled markup. Read it as a spec, or view it in the design tool.

## Checks

```sh
bun run fmt && bun run lint && bun run typecheck && bun test
```

`bun run check:browser`, in this folder, opens both pages in Google Chrome and uses them as a
person would: clicks on the map, arrow keys, search, reloads and downloads. CI runs it on every pull
request. How to run it and add to it: [`.claude/skills/verify-viewer/SKILL.md`](../../.claude/skills/verify-viewer/SKILL.md).

[maplibre-gl]: https://maplibre.org/maplibre-gl-js/docs/
