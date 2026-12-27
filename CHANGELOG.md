# Changelog

All notable changes to Understory. The methodology document is versioned
separately (`docs/METHODOLOGY.md` carries its own changelog); label data
releases are tagged `labels-vX.Y.Z` with their changelog in
`packages/understory-labels/data/CHANGELOG.md`.

## Unreleased

- **Section 4.57 separates real slopes from the edge of the radar's strip.**
  The slope classes used the viewing angle alone, which also changes across
  the strip on flat ground. A second split now removes that change first.
  The slope finding holds (1.7-4.9 times the false alarms at six sites); the
  Chiquitania's slopes turn out to be the strip's edge.
- **The map and plot pages fit on a phone.** On a narrow screen the list and
  the detail panel used to sit beside the map at their desktop widths (648 px
  together), leaving no room for the map. Below 860 px wide the map now sits
  on top, with the list and the detail panel below it, and the page scrolls.
  The report page stacks its rows, so each PASS or FAIL can be read. The
  browser check opens both pages at phone size.
  The page also names its own tab icon, so the browser no longer asks the
  server for one and gets an error.
- **Every study rerun from the public data.** 88 of 90 result files came out
  the same, byte for byte. Two (`precision-forecast`, `self-set-rates`) had
  missed the December 19 rerun; counts move by 1 or 2 and no printed number
  changes. Both are rebuilt and logged in `docs/VALIDATION.md`.
- **The pass/fail rules need enough evidence (method 0.1.14).** One lucky
  matched alert used to pass the 70 % precision rule, and one lucky lead the
  21-day rule. Each now reads PASS or FAIL only when its 95 % range is wholly
  on one side of the line, and "not enough data" otherwise. The thresholds are
  unchanged; the size rule still passes on one find because it states no
  number. Reports now list each lead and the event count per size bin.
- **The plot screener finds far more of the 2020 clearing.** It used a radar
  check that may flag only 1 % of all forest, so it ran out of flags where more was
  cleared. It now sets its cut-off on forest known to have stood through 2020
  (`plot_watch`): 28 % → 92 % of 2020 clearing found in Pará, 9 % → 19 % in Petén.
  Wrong flags go up to 1 % of standing cells. The EUDR pilot table was rebuilt.
- **The plot screener reads loss through 2025.** It used the loss map's 2023
  release, so a plot cleared in 2024 or 2025 came back as "no change". The loss
  band "2022-2023" is now "2022-2025" in every output and in the viewer.
- **Gate 4 uses the right number of radar samples.** C-band forest fails it at 7
  of 12 sites, not 10 (whitepaper section 4.35). The fitted decay times in
  `priors/c-band-gssic-2020/` were rebuilt.
- **Three result files that had missed a rerun were rebuilt**, and sentences that
  did not match their own tables were corrected. All listed in
  `docs/VALIDATION.md`.
- **The map viewer no longer refuses the right label file.** A benchmark
  run scores only the labels inside its area and dates, but the viewer
  counted every label in the file. A label file covering a wider area or
  period than one run was refused as "not the label collection" even when
  it was the exact file the run used. The viewer now compares the file's
  fingerprint (SHA-256) with the one the run recorded, and, when it cannot,
  compares counts only for the labels the run used.
- **Fixes from a second review of the viewer and the cut-off guard.** The map
  opens on the detections, not on every label in a file that may span
  continents. A download that breaks off names its file. When the browser
  cannot compute a fingerprint, the label count is still checked against the
  whole file, so an extra label is caught. On the plot page, a search or
  filter that changes the selected plot now updates the address, and an
  address naming a plot the file does not have no longer keeps that name. The
  cut-off guard reads the code's structure instead of matching text, so it
  catches the old bug however it is spelled. No result changes.
- **The plot screen page keeps the all-plots view in its address.** Opening
  the page used to write the first listed plot into the address, so a
  reload or a shared link zoomed in on that plot. The address now names a
  plot only once someone picks one.
- **Real NISAR files can now get through the pipeline (method 0.1.13).** An
  independent review found four faults that only real files would have shown.
  The test files were laid out differently from the ones the NISAR processor
  (ISCE3) writes, so the tests passed.
  - Every real pair would have been rejected. The code took the name of the
    map-resampling method, "biquintic", for a second elevation model.
  - A stack whose build stopped partway opened as if it were whole.
  - Of two copies of one pair, the partial or older one could be kept.
  - The number of looks was never found, so `understory-detect`'s physics
    detector had nothing to check its measured value against.
  - A fifth fault is in the detector: rain passes stayed in the baseline and
    hid clearings. They are now treated as passes the satellite missed.

- **Alert maps flag the stated share of forest.** Maps used to skip
  cells sitting exactly at the cut-off score, so they flagged slightly less
  forest than stated. A fixed random share of those cells is now flagged
  (`thresholds.flag`), and thirteen studies were rerun on the public data.
  Most numbers move by a point or less; the largest are Oregon's gain from
  a minimum patch size (+7 → +5 points) and the Congo basin at 0.1 %,
  where the old map under-flagged: false alarms 0.89× → 1.02× the target
  in the dating study, and 367 → 413 blocks holding half of them in the
  hotspot study. The EUDR pilot report table was regenerated. Logged in
  `docs/VALIDATION.md`.

- **Thresholds: tied cells counted, one shared module.** The base
  coherence study, the fusion and transfer studies and the block
  bootstrap flagged only cells strictly above the threshold, so cells
  tied at it (coherence is stored in 0.01 steps) were never flagged and
  the base study ran at as little as a sixth of its stated rate. Every
  threshold set at a rate now comes from `understory_core.thresholds`,
  which counts tied cells in the share that makes the rate exact, with a
  test on quantised scores. Rerun on the public data: year-end recall at
  1 % rises 0–5 points (Pará 81 % → 86 %), the partial-clearing table
  rises up to 10 points, and the watch's gains over year-end coherence
  shrink (block bootstrap, Pará +4 to +13 → +4 to +8). In the finding
  ranges, adding coherence to a backscatter watch now holds at nine
  sites, and watching every season is a clear loss in Pará and Oregon as
  well as Sweden. Corrected in sections 4.3–4.6, 4.8, 4.31–4.33, 4.36,
  the abstract findings, the design rules, section 6 and the results
  README. Logged in `docs/VALIDATION.md`.

- **Thresholds: exact in-sample rate, rerun on the public data.** Every
  study that sets its threshold through the shared calibration helpers
  now sets it at a value of the stable-forest sample (inverted-CDF
  quantile), so the sample's own false-alarm rate is exactly the target;
  linear interpolation overshot on small samples. The local calibration
  study no longer lets spread patches overlap and leaves out designs that
  fit fewer than 20 times. Every such study was rerun, along with the 30
  that reach the helpers through the season watch. Cells that moved are
  corrected in sections 4.11, 4.38, 4.40, 4.41, 4.44, 4.45, 4.48, 4.49,
  4.50, 4.51, 4.55–4.57, 4.60, 4.61, 4.63–4.67, 4.70, 4.71, 4.74, 4.76
  and 4.77 and in the EU pilot report (for example, split-sample recall
  with 1,000 labels at 0.1 %: 13 % → 11 %), and section 4.45's sentence
  on where a weaker checker loses most now matches its table. Logged in
  `docs/VALIDATION.md`.

- **Study methods: review fixes, rerun on the public data.** The
  clearing-patch study measures a patch's distance to earlier loss
  outside that patch (large patches within 2 cells: 1,104 → 1,097 of
  1,141), and its prediction checks no longer crash when the watch covers
  none of a group. The
  later-clearing bands are named for what they hold, with values
  unchanged. The dating-lag rule removes the alerts it counts as hits from
  the negatives too, and cells cut only across 2021 and 2022-2023 get
  their own class; section 4.49's table is now generated from
  `dating-lag.json` with a sync test, and two cells move (Pará at 1 % with
  the rule, 1.26× → 1.27×; Mosquitia's fall share, 1 % → 0.5 %). Logged
  in `docs/VALIDATION.md`.

- **Viewer: review fixes.** The plot sheet says when the screener repaired
  a plot's outline, and highlights 2020 loss when that loss is what made a
  no-radar plot a check (as the printable report does). Picking a plot or
  a detection on the map widens the list's filter or search so the pick is
  in the list. Clearing a search that matched nothing returns to the plot
  that was open (an arrow key on the empty list no longer clears it), and
  a selection made before the map had a size is kept. A stale "old marks
  return on reload" warning is cleared once a save succeeds. The score and
  road-shape cut-offs are named display constants.

- **Study inputs: network failures are no longer read as missing data.**
  A coherence layer read returns "absent" only when the archive answers
  404 to a direct request (GDAL words a timeout like a 404); remote reads
  use GDAL's own HTTP retries, and any other failure is raised instead of
  dropping the site from every study as "no coherence". A Sentinel-2
  product that will not open stops the run as an I/O error (so the plot
  screener marks only that tile), a product broken for good can be left
  out by name with its reason, and every cloud and scene cache records
  how many products the archive listed, so a short cache is refused.
  Caches that do not record their year and months are refused (the local
  caches were stamped after checking). The watch scoring, edge threshold
  and local calibration writers give null, not NaN, for an empty class;
  three NaN values in the committed edge-threshold and local-calibration
  files (cells with no clearing) are now null, so the files are strict
  JSON. The precision forecast averages only scored sites. MGRS band X and
  the Norway and Svalbard zone exceptions are handled. Checked against the published results: all 14 layers reported
  missing are real 404s on the archive, and every local cloud and scene
  cache holds every product the archive lists for its site, year and
  months, so no published number changes.

- **Plot screener and pilot report: review fixes.** A self-intersecting
  (bow-tie) plot ring is repaired instead of reading as 0 ha, which used to
  scale its Hansen loss to nothing; a ring that encloses no area is refused
  by feature number; a repaired outline is marked in every output. One
  study tile whose data fail to load (radar signals, cloud record or loss
  map) now marks only its own plots unreadable, with the reason, instead
  of stopping the screen; a bug still fails loudly. Loss on a plot under
  about 50 m2 is capped at its unrounded area. Empty CSV cells replace the
  dash. A point plot on a tile edge is screened. Plot ids
  with a superscript no longer crash the HTML report, and a "|" in an id
  no longer breaks the Markdown table. The CSV gains the reason and later
  loss columns, and the "Loss map only" step names missing radar data as a
  cause. Shares from 99.5 % up to (not including) 100 % now print as
  ">99 %"; four cells of the clearing-patch table change from "100 %" to
  ">99 %" (modelled independent-cell rates), no measured result changes.

- **Detection and plot evidence: review fixes (method 0.1.12).** The
  scene guard's fraction now counts only the pixels a pass scored (with a
  whole-area fallback for thinly scored passes). Masked pixels bridged
  into an event no longer count toward its area. A pair at or past the
  critical baseline is skipped and reported instead of aborting the stack,
  and persistence steps over it; non-finite or missing baselines are
  named. Plot evidence follows the detector's direction (new `--direction`
  flag), marks plots off the stack as `outside_stack` with an empty series
  (also in the CSV and the summary line), works
  in a window around each plot (a file of thousands of plots no longer
  builds a plots x grid array), keeps an id of 0, and reads a bare Polygon
  file as one plot. A prior file with environmental_sigma 0 is refused, and
  a non-positive tile budget is rejected at config load. Synthetic
  benchmark results are unchanged.

- **Core review fixes: stack builder, data search, priors fit.** A build
  whose final geometry screen finds a defect now marks the store poisoned,
  so opening or resuming it fails with "delete it and rebuild" instead of a
  store that looks finished. A build killed after its last append is
  finished on re-run (final screen, provenance), and a reprocessed granule
  at the same midpoint is refused, on a partial resume too. Screening that
  drops a pair from inside a 12-day run now keeps one unbroken run (the one
  a resumed store already started, else the longest), so no 24-day hole
  reaches the rolling baseline; the good pairs left out are listed as
  `excluded_pairs`, not as defects. Effective looks are measured one
  timestep at a time, with the water mask put in the stack's own order. The ASF search now
  retries an incomplete result instead of returning a short list, does not
  retry bad requests, and includes granules acquired on the end date; the
  expected file size comes only from the HDF5 entry. The priors fit takes
  each baseline's median over every pair, floor pairs included, and re-fits
  tau with the ceiling held at 1 when the free fit wants a ceiling above 1;
  a baseline whose median sits at the floor is named in the fit note.
  `residual_z` builds its sigma from the prediction, so an observed 1.0 is
  finite. No committed result changes.

- **Benchmark scoring: review fixes.** Median latency and lead now average
  the two middle values for an even count (the code took the upper one,
  which could turn a 21-day lead FAIL into a PASS). A run scores only the
  labels its area and dates could contain, and records how many it left
  out (`run.labels_in_scope`); the report pins its input files
  (`run.input_sha256`). Kill criteria: no detections against confirmed
  events still fails precision, and says recall is 0 %; precision shows recall and says it is not
  gated; the lead shows the matched sample it is a median of
  (`n_lead_samples`, also on the viewer's Report tab); the size criterion
  says one find passes it. The report's predicted coherence uses the
  detector's own priors and names their version. Config mistakes exit 2
  with a message instead of a traceback. Methodology version 0.1.11.
- **Load-test harness: review fixes.** A timed-out run no longer counts
  finished items twice (which could hide every timed-out item and read as
  a pass); a worker the OS kills is recorded as a failure for its item
  instead of losing the run; the timeout counts from the last arrival and
  stops running workers; timed-out items keep their frame group, so the
  capacity figure divides by every item offered. The alert-latency
  objective now replays measured service times at the real arrival times,
  so a backlog offered all at once is charged its queue wait. Throughput
  scales only by workers that had work; scenario settings a shape does not
  use are refused, and `--n-aoi 0` or `--workers 0` is an error.
- **Label importers: review fixes.** DETER and OPERA polygons that only
  touch the area of interest are dropped instead of becoming line-shaped
  labels; a clipped DETER polygon's area is the part inside the area (so
  edge slivers fall under the minimum size), a missing area is measured from
  the polygon, and the conservation-unit area field is no longer read as the
  polygon's area. Decomposed accents and datetime view dates are handled.
  An OPERA alert's stage and confidence are what at least half its pixels
  reach, so a few confirmed pixels no longer make a mostly first-detection
  polygon confirmed, and a clipped alert is voted on, and size-checked, by
  what lies inside the area; OPERA ids are built from tile, date and
  outline, so adding other alerts no longer renumbers them (an alert that
  grows still gets a new id); a zero area is left out instead of failing
  the schema. Label records refuse unknown fields, and the validator reports
  unreadable files and ids repeated across files instead of crashing.
- **Alerts page: kept marks and keys.** Confirm and reject marks on the
  viewer's alerts page are now kept in the browser for that report, detector
  and run, so a reload keeps them; a "clear" link removes them after asking,
  only ids the loaded report still has are read back, two tabs on one run
  do not overwrite each other, and the queue says when the browser could
  not keep them. The arrow keys (or `j`/`k`) move
  through the queue and `c`/`x` confirm or reject; the map keeps its arrow
  keys. A filter change keeps the selection only if the list still shows it.
- **Plot review page: search, keys and shareable links.** The viewer's
  plot-screen page has a search box for plot ids, moves between plots with
  the arrow keys (or `j`/`k`), keeps the selected plot in the address
  (`&plot=<id>`) so a link opens on it, says "3 of 12 plots" when a filter
  or search narrows the list, and links the screener's printable report and
  CSV when they exist. The dev server now serves files named `plots.csv`
  and `plots.html` only, the report under a sandbox policy. A repeated line in the page's load-error hint is gone.
- **What the land looked like after a missed clearing (`understory-patch-cover`).**
  For each large 2020 clearing (20+ cells), ESA WorldCover 2021's tree-cover
  share, Hansen's 2020 loss share and 2000 tree cover, for patches the watch
  found and missed, at all twelve tiles (`results/public-coherence/patch-cover.json`,
  new section in `docs/CLEARING_PATCHES.md`). Petén's missed large patches
  are a median 99 % tree cover in 2021 against 58 % for found ones, with the
  same Hansen loss share (about 90 %); the split repeats within the six
  tiles with enough of both, but the label keeps most clear-cuts as tree
  cover at several tiles, so it is weak evidence that forest stands. Two
  pre-registered predictions held clearly; the third held by one point,
  read as no difference. `site_signals` now also returns the 2020 loss
  share and 2000 tree cover.
- **Viewer review fixes (alerts and report screens).** The Report tab now
  shows when the run happened, from the report's own `run.generated_at`
  (converted to UTC), with the file date only as a fallback, and refuses a
  report schema version it does not read. Loading now checks GeoJSON shapes
  all the way down, real calendar dates (no 30 February), and duplicate
  detection, alert and label ids, so bad input is a named error instead of a
  blank page or a dot at NaN. Empty geometries stay loadable, as the Python
  matcher scores them, and are left off the map. Synthetic runs no longer
  print "No kill condition met"; each synthetic criterion shows the verdict
  the scaffolding would have given. The queue no longer claims scores are
  calibrated, and `?report=`, `?alerts=`, `?labels=` and `?aoi=` must be
  paths on the viewer's own server.
- **Code review fixes (later-year checks and shared caches).** A review of
  `later_clearing`, `hidden_alerts`, `false_alarm_looks` and `s2_cloud`
  found latent bugs, now fixed. The two 2021 Sentinel-2 caches are read
  through one helper with their months (January-June, July-December); on a
  fresh checkout `false-alarm-looks` and `disputed-clearing` would have
  filled both with the whole year and counted 2021 twice. New caches record
  their year and months and refuse a mismatched request. A site with no
  quiet month now reads "unknown" rather than 0 % open; WorldCover no-data
  cells stay out of both WorldCover groups; the distance-matched lift
  counts observed and expected cuts over the same bands; empty groups give
  null instead of NaN; hidden-alert shares need 30 alerts, like the AUC.
  Reruns on real data: `later-clearing`, `false-alarm-looks` and
  `disputed-clearing` are unchanged; `hidden-alerts` drops five shares
  that came from 5 to 22 alerts, none of which the whitepaper cites.

- **Printable plot-screen report.** `understory-screen-plots` now also
  writes `plots.html`: one self-contained page (no scripts, fonts or
  remote files) with counts by what a reviewer does next, then every plot
  most urgent first, with its status, the next step in plain words, the
  radar and Sentinel-2 facts and Hansen loss by year band (loss after 2020
  in red), plus each plot's size and how many of its watched radar cells
  were flagged. It prints cleanly and uses the same groups and words as
  the viewer's plot-screen page; a test keeps the two in step. A review
  before merge added: UTF-8 output everywhere, red on 2020 loss when no
  radar saw it, its own next step for loss on ground the radar does not
  watch, and natural ordering of plot ids.

- **Radar contrast of large and lone clearings.** `understory-radar-contrast`
  ranks 2020 clearing cells' coherence and VH drop among stable forest,
  season by season, and each large patch's best-season rank. At Petén,
  large clearings stand out less than lone cleared cells in all six
  season-and-signal pairs (Riau 5 of 6, other tiles 0 to 3), and missed
  large patches rank 0.81 in coherence against 0.96 for found ones: changed,
  but not enough for the watch's 1 % budget. Petén's stable forest gains
  0.67 dB of VH backscatter in spring, so the forest-drop prediction failed.
  A code review before merge moved the reference to stable forest, guarded
  empty groups and limited the claims to what the ranks show. Added to
  `docs/CLEARING_PATCHES.md`.

- **Is Petén's miss about timing? No.** `understory-clearing-timing` uses
  the Sentinel-2 scene class to find when each large 2020 clearing first
  turns bare and stays bare, for found and missed patches. Hardly any large
  Petén clearing turns bare in the radar's winter baseline, and clouds were
  not hiding winter clearing, so that explanation is ruled out; both
  committed predictions failed. Central American clearings mostly do not
  stay bare (82-93 % at Petén); elsewhere, missed large patches are late
  clearings (first bare in September-November at five tiles). A code review
  before merge tightened the method: stray one-look "bare" months, cells
  outside the watch, cloudy winters and median rounding no longer bias the
  dates. Added to `docs/CLEARING_PATCHES.md`.

- **Plot-screen review in the viewer.** `understory-screen-plots` now also
  writes `plots.geojson` (each plot's outline with its sheet), and the
  viewer opens it with `?screen=`: plots on the map coloured by what a
  reviewer should do next, a list with the plots to check first at the top
  and a filter per group, and each plot's sheet with its next step in plain
  words and its Hansen loss by year band. Missing fields are named errors.
  A review of this change also tightened the screener: a flagged plot with
  Hansen loss in any year after 2020 (not only 2021) now reads "loss after
  2020, change seen in 2020: check", and a plot with no watched forest but
  loss in 2020 or later reads as a check instead of "no watched forest".
  The viewer only opens screen files from its own server and only links
  http(s) sources.

- **Code review fixes (pilot report and shared watch code).** The pilot
  report now leaves out any share drawn from fewer than 50 alerts, not
  just the 2021 column: the Congo basin's fall "no clear image" share came
  from 26 alerts and now reads "–" instead of "0 %". It no longer crashes
  on a site a study could not read or a group with no alerts, picks the
  1 % rate by value rather than by position, and rounds before choosing
  how many decimals to show. `confirm-watch` no longer writes NaN for a
  site with no alerts, and `confirm-watch` and `optical-wait` refuse a
  `--sites` run that would drop other sites from their result file.

- **Code review fixes (plot screener and clearing-patch study).** A code
  review of #125 and #126 found real bugs, now fixed and rerun on real
  data. Screener: the Hansen read window dropped the last row and column
  of each plot, so loss was undercounted (the Pará check cells now read
  0.85 and 0.69 ha of 2020 loss, not 0.46 and 0.69); multi-part plots
  with rings drawn in mixed directions got near-zero areas; one unreadable
  tile stopped the whole screen; a plot with Hansen loss in 2020 or later
  and no radar change read as unchanged (it now has its own "check"
  status); slivers could report more loss than their area; null ids broke
  id matching. Clearing patches: patches are now built from whole 2020
  clearings, not cut by the watch's forest mask; the size result is now
  backed by a per-cell rate and an independent-cells baseline, because
  the any-cell rule made the committed size prediction near-certain;
  distance bands are labelled for Euclidean distances; the timing
  prediction needs 10 found patches to be scored; missing prior-loss
  values count as lost. New result: at Petén and Riau a cell in a large
  clearing is flagged less often than a lone cleared cell.

- **Which clearings the radar watch sees.** `understory-clearing-patches`
  groups 2020 Hansen clearing into patches at all twelve tiles and reports,
  per site, how often the 2020 watch finds patches of each size and
  distance from earlier loss, and in which season it first sees the large
  ones. It measures the patch features that published studies of
  trafficking-linked forest loss in Central America use (Sesnie et al.
  2017). After the review fixes below, large patches (20+ cells, ~16 ha)
  are found 49-98 % of the time at the eleven tiles with more than one,
  single cells 4.5-51 %; Petén is the weak case at 49 %. Results are per
  site only, with no coordinates. Written up in `docs/CLEARING_PATCHES.md`,
  with a pre-registered prediction (held 11/11 for size, but near-certain
  by construction; untestable for distance; failed for timing).

- **Plot screener.** `understory-screen-plots` reads a buyer's GeoJSON plot file and writes one
  sheet per plot: Hansen loss by year band at 30 m, the first 2020 radar
  alert season, whether Sentinel-2 had a clear look by 31 December 2020, and
  one of the pilot report's four statuses. Plots outside the study tiles or
  without watched forest are listed as such. Checked end to end on real
  cells at the Pará tile; no screen output is committed until a real plot
  file is run. Documented in `docs/PILOT_EUDR.md`.

- **EUDR pilot report.** `docs/PILOT_EUDR.md` turns the existing real
  results into a pilot-style report for one buyer: EU operators and
  traders screening plots under the EU Deforestation Regulation, whose
  cut-off year (2020) is the year the public Sentinel-1 coherence data
  covers. `understory-pilot-report` writes its table and
  `results/public-coherence/pilot-eudr.json` from five result files and
  runs no new analysis; a test fails if the report drifts from the data.
- **False-alarm looks.** `understory-false-alarm-looks` checks the
  watch's false alarms in Sentinel-2's 2020 and 2021 scene class, split
  by WorldCover class, against a prediction committed first (whitepaper
  section 4.76, finding 77). All three parts held, (a) at 11 of 12
  sites. The "two maps, no images" limitation is rewritten. The recipe
  is now section 4.77.
- **Second validation pass.** Reran the three newest studies from the
  public sources (identical results), recomputed about 135 numbers in
  the whitepaper from their results files and corrected the 15 that
  were wrong or overstated, checked all 14 references and corrected five sentences that
  said more than their source, and updated the README's summary of what
  is measured. Every check and change is listed in `docs/VALIDATION.md`.
- **Optical label sensitivity.** `understory-optical-label-sensitivity`
  reruns section 4.73's scoring with the month threshold at 2 %, 5 %,
  10 % and every month, under a majority and a strict clearing rule,
  against a prediction committed first (whitepaper section 4.75,
  finding 76). The gap held in 64 of 66 cases. The recipe is now
  section 4.76.
- **Disputed clearing.** `understory-disputed-clearing` checks the
  Sentinel-2 scene-class clearings that Hansen never records against the
  radar watch and the 2021 looks, against a prediction committed first
  (whitepaper section 4.74, finding 75, lesson 49). The prediction held
  in part: (a) 2 of 3, (b) 2 of 2 testable, (c) 5 of 6. The recipe is
  now section 4.75.
- **Optical labels.** `understory-optical-labels` labels forest cells
  cleared or stable from 2020's Sentinel-2 scene classes alone and
  scores the watch on them against its Hansen scores, with a prediction
  committed first (whitepaper section 4.73, finding 74, lesson 48). The
  prediction failed: scene-label precision was 15–82 points below
  Hansen's. The recipe is now section 4.74.
- **Validation pass.** Reran five studies and two core sites from the
  public sources (identical results), checked every reference against
  its source and corrected four sentences that overstated them (Engert
  et al. 2024, Sesnie et al. 2017, McSweeney et al. 2014, and the
  wavelength-squared step from Zebker and Villasenor 1992). Fixed
  `s2_cloud.site_days`, which merged overlapping Sentinel-2 squares in
  an order that changed between runs; rebuilt the scene caches and reran
  `scene-check`, `combined-grade`, `grade-choice`, `next-year-look` and
  `season-window` (0.002–0.16 % of cells changed; four reported numbers
  moved by a point or 0.01, and no finding changed).
- **Season window.** `understory-season-window` picks the months to
  trust the Sentinel-2 scene class from 2020 looks without labels and
  tests them, and all of 2021, on every 2020 watch alert, against a
  prediction committed first (whitepaper section 4.72, finding 73,
  lesson 47). The recipe is now section 4.73.
- **Next-year look.** `understory-next-year-look` reads Sentinel-2's
  scene classes for January to June 2021 and judges the 2020 watch
  alerts that had no clear 2020 look, against a prediction committed
  first (whitepaper section 4.71, finding 72, lesson 46). `s2_cloud`'s
  `site_days` and `site_scene` take a year and a set of months. The
  recipe is now section 4.72.
- **Grade choice.** `understory-grade-choice` draws 25 to 200 real
  labelled alerts at each site and keeps the combined grade only if it
  sorts the draw better than the scene class, against a prediction
  committed first (whitepaper section 4.70, finding 71, lesson 45).
  `combined_grade.site_graded_alerts` now returns the scored alerts.
  The recipe is now section 4.71.
- **Combined grade.** `understory-combined-grade` scores the radar
  decay-time grade, the Sentinel-2 scene grade and their mean rank on
  the same alerts, against a prediction committed first (whitepaper
  section 4.69, finding 70, lesson 44). The recipe is now section 4.70.
- **Scene check.** `understory-scene-check` counts Sentinel-2's
  vegetation and not-vegetated scene classes in the clear looks after
  each 2020 watch alert and scores them as a confirmation, against a
  prediction committed first (whitepaper section 4.68, finding 69,
  lesson 43). `s2_cloud` gains `site_days` and `site_scene`, and its
  caches are now written whole or not at all. The recipe is now
  section 4.69.
- **Hidden alerts.** `understory-hidden-alerts` compares the 2020 watch
  alerts that got no clear Sentinel-2 look before the year ended with
  the rest, overall and within the fall, and scores the decay-time
  grade on them, against a prediction committed first (whitepaper
  section 4.67, finding 68, lesson 42). The recipe is now section 4.68.
- **Optical wait.** `understory-optical-wait` finds, for every 2020
  watch alert at the twelve sites, whether a clear Sentinel-2 look came
  in the month after its season, against a prediction committed first
  (whitepaper section 4.66, finding 67, lesson 41). The wait is longest
  for fall alerts and in the boreal sites. The recipe is now section
  4.67.
- **Real cloud.** `understory-cloud-audit` reads Sentinel-2 Level-2A
  scene classification for 2020 (`s2_cloud`, from Google Cloud's public
  Sentinel-2 archive) and reruns the section 4.45 label check under real
  cloud at the twelve sites, against a prediction committed first
  (whitepaper section 4.65, finding 66, lesson 40). Cloud hid at most
  0.5 % of checked labels. The recipe is now section 4.66.
- **Decay grade against a cut budget.** `understory-grade-vs-budget`
  compares the section 4.59 high grade with the section 4.19 watch cut
  to send as many alerts, at 24 tiles, against a prediction committed
  first (whitepaper section 4.64, finding 65, lesson 39). Where the
  grade works it is cleaner at 11 of 13 tiles and finds more at 12;
  where it fails, a cut budget is better. The recipe is now section
  4.65.
- **Watching near earlier clearing.** `understory-edge-watch` runs the
  section 4.19 watch on all forest and on forest within 2 or 5 cells of
  pre-2020 loss at 24 tiles, with controls for the number of alerts
  (whitepaper section 4.63, finding 64, lesson 38). The narrow zone helps
  only by sending fewer alerts, except in the Congo basin. The recipe is
  now section 4.64.
- **Real-alert forecast.** `understory-precision-forecast` forecasts
  each tile's share of real alerts from Hansen's 2019 loss and the study
  sites' mean recall and false-alarm rate, and checks it against what the
  watch gave at 23 tiles (whitepaper section 4.62, finding 63, lesson
  37). It calls the majority right at 19. The recipe is now section 4.63.
- **New-site test of the watch.** `understory-watch-new-sites` runs the
  section 4.19 watch and the section 4.59 grade at six more tiles never
  used before, against predictions committed first (whitepaper section
  4.61, finding 62, lesson 36). The false-alarm promise and typical
  recall held; the decay grade failed in Mato Grosso's soy and pasture.
  The recipe is now section 4.62.
- **New-site test of the decay-time grade.**
  `understory-decay-grade-new-sites` runs the section 4.59 grade at six
  tiles never used before, against predictions committed first
  (whitepaper section 4.60, finding 61). Three held, none was
  contradicted, Rondônia fell just short and two tiles could not be
  tested. The recipe is now section 4.61.
- **Decay-time grade.** `understory-decay-grade` reads the coherence
  data set's fitted decay time, long-term coherence and fit error in
  the season each section 4.19 alert was raised, and grades alerts by
  decay time (whitepaper section 4.59, finding 60, lesson 35). At eight
  sites the high grade is 71–98 % clearing; at four smallholder and
  fire frontiers it does not help. The recipe is now section 4.60.
- **Confirmed alerts.** `understory-confirm-watch` grades the section
  4.19 watch's alerts by whether a later 2020 season still shows the
  change (whitepaper section 4.58, finding 59, lesson 34). Most false
  alarms are confirmed as often as clearings, so confirmation is a grade,
  not a filter. The recipe is now section 4.59.

- **Terrain and the watch.** `understory-terrain-watch` reads each
  Sentinel-1 pass's local incidence angle from the coherence data set and
  scores the section 4.19 watch on ground tilted toward the radar, level
  ground and ground tilted away, with one threshold and with one per
  class (whitepaper section 4.57, finding 58, lesson 33). Slopes get
  more of the false alarms; separate thresholds do not find more. The
  recipe is now section 4.58.

- **Open woodland.** `understory-woodland-watch` runs the section 4.19
  no-label watch on woodland with 30–70 % canopy, alone and pooled with
  forest (whitepaper section 4.56, finding 57, lesson 32). Woodland holds
  up to a quarter of a year's clearing, can be watched on its own budget
  at about half the forest recall, and must not be pooled with forest.
  The recipe is now section 4.57.

- **Real data only.** Every result in the whitepaper and in
  `results/public-coherence/` now comes from real, public data. The two
  studies built on simulated cloud (`understory-cloud-correction`,
  `understory-patchy-cloud`, whitepaper sections 4.46 and 4.47, findings
  47 and 48) are taken out with their results and figure;
  `understory-audit-sensitivity` no longer hides labels under random
  cloud, and section 4.45 now reports only checkers defined by Hansen's
  real loss fractions. Section 5's generated-scene benchmarks are
  relabelled as code checks, not findings, and two predictions that gave
  invented numbers now give none.

- **Labels for the mask choice.** `understory-mask-label-check` draws 10
  to 200 labelled 2020 clearings per site and measures how often they make
  the right call on the section 4.53 winter mask (whitepaper section 4.55,
  finding 56). About 200 are enough where the choice matters.
- **A failed warning, kept.** `understory-mask-warning` tests whether the
  radar alone can warn that the section 4.53 mask hides clearings, by how
  close the dropped cells sit to the watch's flags. It cannot (whitepaper
  section 4.54, finding 55): the same closeness marks false-alarm
  hotspots in the frontiers and cutting fronts in the boreal.
- **A forest mask from the radar itself.** `understory-radar-forest-mask`
  drops the forest that looked most open in the winter radar before
  running the section 4.19 watch (whitepaper section 4.53, finding 54).
  It helps in the dry-season frontiers and hurts in the boreal, where the
  winter is the cutting season.
- **Agreed forest and the no-label watch.** `understory-agreed-forest-watch`
  runs the section 4.19 watch on all forest and on forest both Hansen and
  WorldCover 2020 map as forest, scoring both on every 2020 clearing
  (whitepaper section 4.52, finding 53). A same-year map hides up to 61 %
  of the year's clearings, so the recipe, lesson 31 and the NISAR advice
  now say to mask the watch only with earlier maps.
- **Who can use sections 4.50–4.51.** The whitepaper gains lesson 31
  (calibrate only on forest two maps agree on), its NISAR validation
  advice says where to look for false alarms and how to define stable
  forest in frontier forests, and its limitations say what was not
  checked on images.

- **What false alarms sit on.** `understory-hotspot-cover` reads
  WorldCover 2020 under the watch's false alarms and sets the threshold
  again on forest both Hansen and WorldCover agree on. In four forests
  most strict false alarms are where the maps disagree, and agreement
  raises Petén's recall at 1 % from 20 % to 33 %. Whitepaper section
  4.51, finding 52 and a recipe row; the recipe moves to 4.52.

- **Where false alarms fall.** `understory-false-alarm-hotspots` counts
  how many 1 km and 5 km blocks hold half the watch's false alarms,
  against chance. At eleven sites they crowd 2–9 times more than
  chance; the Congo basin's are scattered. Whitepaper section 4.50,
  finding 51, lesson 30 and a recipe row; the recipe moves to 4.51.

- **Figure for section 4.49.** `real-dating-lag` shows each site's
  year-end false alarms at 0.1 %, split by what Hansen records later.

- **What the dating lag does to a year's validation.**
  `understory-dating-lag` scores the 2020 watch against forest standing
  at the year's end, splits its false alarms by what Hansen records
  later, and applies the rule of counting fall alerts on next year's
  loss as hits. It matters at 0.1 % in Riau and Alberta and little
  elsewhere. Whitepaper section 4.49, finding 50 and the recipe; the
  recipe moves to section 4.50.

- **Who can use section 4.48.** The whitepaper gains lesson 29 (score
  late-year alerts against next year's loss as well), and its NISAR
  validation advice now says to count late-year alerts against the
  following year's optical loss.

- **When the early sign comes.** `understory-later-clearing` now records
  the first season each flagged cell passes the threshold. The excess
  clearing in 2021 comes mostly from alerts in September–November,
  pointing to late-2020 clearing that Landsat dated to 2021. Added to
  whitepaper section 4.48 and finding 49.

- **Are false alarms early warnings?** `understory-later-clearing`
  measures how often forest the watch flags in 2020 is cleared in 2021
  and in 2022–2023, against unflagged forest at the same distance from
  old clearing. A weak, short sign at six sites, none or the reverse at
  the rest. Whitepaper section 4.48 and finding 49; the recipe moves to
  section 4.49.

- **Who can use sections 4.45–4.47.** The whitepaper gains lesson 28
  (count what the cloud hid), and its NISAR advice and limitations now
  say how to handle cloud-hidden labels and what was not simulated.

- **Figure for section 4.46.** `real-cloud-correction` plots, per site,
  false alarms at a 0.1 % target, as a multiple of the target, with
  cloud-hidden labels dropped, dropped and corrected, and clean.

- **Cloud in patches.** `understory-patchy-cloud` repeats section 4.46's
  correction with half of each site hidden at random or in smooth
  patches about 1 km or 10 km across. Patches leave the median rate in
  place but widen its spread from year to year. Whitepaper section
  4.47 and finding 48; the recipe moves to section 4.48.

- **Correcting for labels hidden by cloud.** `understory-cloud-correction`
  repeats section 4.45's cloudy label checks, dropping the hidden cells
  and scaling the rate by the share of checked cells that could be
  seen. False alarms return to about where clean labels put them at a
  small cost in recall. Whitepaper section 4.46 and finding 47; the
  recipe moves to section 4.47.

- **How good the label checker must be.** `understory-audit-sensitivity`
  repeats section 4.44's check of the top labels with checkers who see
  only half- or three-quarter-cleared cells, or have a quarter or half
  of the checked cells hidden by cloud. Cloud, not a blunt eye, spoils
  the check. Whitepaper section 4.45 and finding 46; the recipe moves to
  section 4.46.

- **Figure for section 4.44.** `real-label-audit` plots, per site, the
  recall at a 0.1 % target with last year's forest unchecked, with the
  top 1,024 labels checked, and with every label clean.

- **Who can use sections 4.43 and 4.44.** The whitepaper gains lesson
  27 (check the top of the labels, not all of them, and not their
  distance), and its NISAR advice, limitations and summary now say how
  to check labels for the current year.

- **Checking only the top of the labels.** `understory-label-audit`
  ranks 16,000 labels from forest standing at the end of 2019 with the
  two-signal watch and drops cells visibly cleared in 2020 from the top
  64–10,240, before setting the threshold. Checking about 1,000 cells
  recovers most of a 0.1 % rate's recall. Whitepaper section 4.44 and
  finding 45; the recipe moves to section 4.45.

- **Labels far from old clearing.** `understory-distant-labels` sets the
  two-signal watch's threshold on forest standing at the end of 2019 at
  least 3, 10 and 30 cells from 2001–2019 loss. Near distances leave
  this year's clearing in the labels; far ones give labels quieter than
  the watched forest, with false alarms up to 55 times a 0.1 % target.
  Whitepaper section 4.43 and finding 44; the recipe moves to section
  4.44.

- **Figure for section 4.42.** `real-label-timing` plots, per site, the
  recall at a 0.1 % target when the threshold is set on stable forest
  known after the fact, on forest standing last year, and on that
  forest with the rate raised by 2019's clearing. It is drawn from
  `standing-labels.json` and embedded in the whitepaper.
- **Who can use sections 4.41 and 4.42.** The whitepaper gains lesson 26
  (a strict rate is only as good as this year's labels), a limitation
  saying most labelled recalls use labels known after the fact, and
  section 6's advice on calibration and on reporting several rates now
  says which labels a threshold may be set on.

- **Labels a user really has.** `understory-standing-labels` sets the
  two-signal watch's threshold on forest standing at the end of 2019,
  which holds 2020's clearing, beside section 4.41's clean labels. At
  0.1 % mean recall falls from 35 % to 6 %. Whitepaper section 4.42 and
  finding 43; the recipe moves to section 4.43.

- **Labels for a stricter rate.** `understory-label-budget` ranks and
  thresholds the two-signal watch on 250–16,000 randomly scattered
  stable cells, and on a split sample. About 15 cells over the rate are
  needed: 1,000 at 1 %, 16,000 at 0.1 %. Whitepaper section 4.41 and
  finding 42; the recipe moves to section 4.42.

- **Who can use sections 4.39 and 4.40.** The whitepaper gains lesson
  25 (with no labels, a watch can keep its false-alarm promise or find
  the year's clearing, not both), section 6's advice on calibrating per
  region now says the stable forest should be labelled, and the summary
  lists ten things the NISAR community can use.

- **A no-label budget from last year's clearing.** `understory-forecast-budget`
  runs the self-set two-signal watch with the false-alarm target plus
  2019's clearing share from Hansen, and with 2020's own share as the
  best a forecast could do. At a 1 % target mean recall rises from 33 %
  to 57 %, but false alarms on stable forest exceed the target at nine
  sites. Whitepaper section 4.40 and finding 41; the recipe moves to
  section 4.41.

- **A watch with no labels at stricter rates.** `understory-self-set-rates`
  runs section 4.19's self-set two-signal watch at yearly budgets of
  1 %, 0.3 %, 0.1 % and 0.03 %, beside the most recall each budget
  allows and the labelled watch of section 4.37. A self-set budget caps
  alerts: lowering it to 0.1 % drops mean recall to 6 %, against 34 %
  with labels. Whitepaper section 4.39 and finding 40; the recipe moves
  to section 4.40.

- **Who can use section 4.38.** The whitepaper gains lesson 24 (decide
  what counts as forest before deciding how sure to be), and section 6's
  advice on forest masks and on reporting several false-alarm rates now
  says the mask comes first.

- **Whole-tile alerts at stricter rates.** `understory-tile-alert-rates`
  flags every cell of each tile at the four false-alarm rates of section
  4.37, with no mask and inside the section 4.22 forest mask. A stricter
  rate leaves the unmasked share of alerts on 2020 loss about where it
  was; inside the mask it rises to 72–96 % at 0.1 %. Whitepaper section
  4.38 and finding 39; the recipe moves to section 4.39.

- **Figure for section 4.37.** `understory-paper figures` draws
  `real-operating-points`, the two-signal watch's recall at 1 % and
  0.1 % false alarms by site, and the whitepaper embeds it; `make paper`
  checks the two copies match.

- **Who can use section 4.37.** The whitepaper gains lesson 23 (a
  false-alarm rate is a decision about what an alert costs), a section 6
  recommendation to report accuracy at more than one false-alarm rate,
  and the summary lists nine things the NISAR community can use.

- **The watch at stricter false-alarm rates.** `understory-operating-points`
  reads the two-signal watch at 1 %, 0.3 %, 0.1 % and 0.03 % false
  alarms at all twelve sites, with 9 km ranges on recall, the area of
  forest flagged and the share of alerts on clearing. Whitepaper section
  4.37 and finding 38; the recipe moves to section 4.38.

- **Who can use section 4.36.** The whitepaper gains lesson 22 (report a
  design choice by its paired gain and range), section 6's advice on
  coherence and backscatter now cites the twelve-site ranges, the
  limitations note which choices have ranges, and the summary lists
  eight things the NISAR community can use.

- **Ranges on the watch's design choices.** `understory-finding-ranges`
  puts 9 km block-bootstrap ranges on the paired recall gain behind four
  choices at all twelve sites. Adding coherence to a backscatter watch
  holds at eight sites (+2 to +28 points) and reverses only in Petén;
  watching every season holds at four and reverses in Sweden. Whitepaper
  section 4.36 and finding 37; the recipe moves to section 4.37.

- **Who can use section 4.35.** The whitepaper gains lesson 21 (a
  pass/fail rule written before the data is worth having), a section 6
  recommendation to run gate 4 on the first NISAR stacks, and the summary
  now lists seven things the NISAR community can use.
- **No decay time fitted at the floor.** `fit_priors` now keeps the prior
  decay time for any class with half or more of its pixels at the estimator
  floor on the shortest pairs, gate 4's failure line, and records why. On the
  public C-band data the old fit gave forest decay times of 534 and 5,000
  days there. The C-band prior sets and `cband-priors.json` are refitted;
  the forest decay times in whitepaper section 4.35 are unchanged.
- **Decay priors and gate 4 on real data.** New `understory-cband-priors`
  runs the project's prior fit, unchanged, on the public C-band coherence at
  6–48 days for all twelve sites and writes one prior set per site to
  `priors/c-band-gssic-2020/`. Gate 4 fails at ten sites; forest decay is
  measurable only in boreal forest and leaf-off seasons. The fit note now
  says when a stack has several baselines but only the shortest rises above
  the estimator floor. Whitepaper section 4.35, finding 36 and a recipe row;
  the recipe moves to section 4.36. Results README finding 50.
- **Who can use sections 4.33–4.34.** The whitepaper gains lessons 19
  (a 12-day mission's longer pairs carry a signal of their own) and 20
  (signals, unlike clean-up steps, should not be chosen per region on a
  little labelled ground), a section 6 recommendation to keep the longer
  pairs and fit each season's decay, and the summary now lists six things
  the NISAR community can use.
- **Choosing the watch's signals on half a tile.** New
  `understory-signal-choice` picks the best of the seven sets of
  coherence, VH drop and τ on one half of each tile and scores it on the
  other. It does no better than using all three (59 % against 60 %) and
  loses up to 13 points when a half chooses badly. Whitepaper section
  4.34, finding 35 and a recipe row; the recipe moves to section 4.35.
  `decay_signal.decay_inputs` now returns the watch's inputs with τ.
- **The fitted decay time as a third watch signal.** New
  `understory-decay-signal` ranks each growing season's fitted decay time τ
  against stable forest and adds it to the two-signal watch, scoring the
  gain with 9 km block-bootstrap ranges. It helps at six sites, most in
  Riau (43 % to 68 %), and costs 1–3 points at four where clearing is
  smallholder or burned. Whitepaper section 4.33, finding 34 and a recipe
  row; the recipe moves to section 4.34. Results README finding 48.
- **Who can use sections 4.31–4.32.** The whitepaper gains lessons 17
  (a missed pass costs more than a shorter pair gains) and 18 (one tile
  holds fewer independent samples than its cell count), two section 6
  recommendations (score a missed pass as its own interval; report
  block-bootstrap ranges and validate on many tiles), and the abstract
  now names five things NISAR users can use now.
- **Ranges that allow for neighbouring cells.** `understory-block-bootstrap`
  resamples 1, 10, 40 and 100-cell blocks to give 95 % ranges for recall
  at 1 % false alarms and AUC, for year-end coherence and the two-signal
  watch, and for the watch's paired gain. 9 km blocks give ranges 2–16
  times the naive ones; the watch's gain holds at six sites and is
  within noise at four. Whitepaper section 4.32, finding 33 and a
  revised limitation; the recipe moves to section 4.33.
- **Which repeat interval.** `understory-repeat-interval` scores
  September–November coherence at 6, 12, 18, 24, 36 and 48 days, and the
  fitted decay, against stable forest at each site. 12 days is best or
  within 2 points at ten of twelve sites; a 24-day pair finds 4–35 points
  less at nine. Whitepaper section 4.31 and finding 32; the recipe moves
  to section 4.32.
- **Choosing the clean-up step with no labels.** `understory-label-free-choice`
  tests a rule that needs no loss map: use the ring where the share of
  the top-1 % alerts that are lone cells passes a cut-off tuned on other
  sites, else the patch filter. It gains 3.2 points of loss area on
  average against 2.7 for the patch filter alone, and loses up to 9.5;
  labels for half the tile gain 4.1. Whitepaper section 4.30 and finding
  31; the recipe moves to section 4.31.
- **Who can use sections 4.27–4.29.** The whitepaper's "why this
  matters" list gains lessons 15 and 16 (cell recall is not area found;
  choose clean-up steps on local labels), section 6 gains two
  recommendations for NISAR products, and the abstract names four things
  NISAR users can use now.
- **Choosing the clean-up step from half a tile.** `understory-clean-up-choice`
  picks none, a 4-cell minimum or a one-cell ring on one half of each
  tile using the Hansen labels and scores the pick on the other half. It
  gains 4.1 points of 2020 loss area on average and never loses more than
  0.9; any fixed step can lose 4.5–15.9. Whitepaper section 4.29 and
  finding 30; the recipe moves to section 4.30.
- **Growing alerts into clearing edges.** `understory-grow-alerts` adds
  cells next to an alert at a looser threshold and raises the strict one
  to keep 1 % false alarms. A one-cell ring finds 1–10 more points of
  2020 loss area at nine sites and 4–9 fewer at three; classic
  hysteresis cannot hold the rate at most sites. Whitepaper section 4.28
  and finding 29; the recipe moves to section 4.29.
- **Loss area found.** `understory-loss-area` scores the two-signal
  watch the way alert products are scored: by the share of each site's
  2020 loss area it flags, each cell weighted by how much of it was lost.
  It is 23–82 %, 5–14 points below the cell recall at ten sites, because
  partly cleared cells are mostly missed. Whitepaper section 4.27 and
  finding 28; the recipe moves to section 4.28.
- **Who can use sections 4.24–4.26.** The whitepaper's "why this
  matters" list gains lessons 13 and 14 (a model does not replace a
  map; part of a weak smallholder result is the cell size), and the
  abstract names the cell-size ceiling as a third thing NISAR users can
  use now.
- **How much loss a cell can see.** `understory-cell-size` groups
  Hansen's ~30 m 2020 loss into cells of 56–223 m and reports the share
  of loss area in cells at least half lost. At ~90 m it is 70–90 % at nine
  sites and 31–41 % in the Congo basin; at 56 m, 88–97 % and 76 %. New
  figure `real-cell-size`; whitepaper section 4.26 and finding 27; the
  recipe moves to section 4.27.
- **Sorting alerts with the radar alone.** `understory-alert-sorting`
  fits "has 2020 loss" on twelve seasonal scores among each site's
  alerts, within the tile and from the other eleven sites, and compares
  it with dropping cells open in December–February at the same recall.
  Trained elsewhere it does no better than that rule at ten sites, and
  neither can sort the Congo basin. Whitepaper section 4.25 and finding
  26; the recipe moves to section 4.26.
- **Minimum patch size.** `understory-patch-filter` keeps only the
  two-signal watch's alerts in groups of 2–16 touching cells and lowers
  the threshold to hold 1 % false alarms on stable forest. A 4–8 cell
  minimum finds 2–14 points more clearing at seven sites and 1–11 fewer
  at five, most in the Congo basin. New figure `real-patch-filter`;
  whitepaper section 4.24, finding 25 and lesson 12; the recipe moves
  to section 4.25.
- **Who can use sections 4.20–4.23.** The whitepaper's "why this
  matters" list gains forestry regulators and lessons 9–11 (how long the
  evidence lasts, which mask, dating a harvest), and section 6 gains
  three recommendations for NISAR users built on them.
- **Dating a harvest from one year of radar.** `understory-harvest-age`
  fits the Hansen year of loss on seasonal coherence and backscatter on
  the west half of each tile and tests it on the east. In managed forest
  it dates half to two-thirds of cuts within three years; in the tropics
  it does no better than a guess. Whitepaper section 4.23 and finding
  24; the recipe moves to section 4.24.
- **A mask that keeps regrown fallow.** `understory-alert-anatomy` adds a
  fifth setting, forest in 2000 with cells open in December–February
  dropped, and counts the alerts that land on 2020 loss. In the Congo
  basin it keeps 97 % of them, against 16 % for the strict forest mask.
  Whitepaper section 4.22.
- **Where a whole site's alerts land.** `understory-alert-anatomy`
  applies the two-signal watch's threshold to every cell in each tile and
  splits the alerts by Hansen history and WorldCover 2020, with no mask,
  dropping cells open in December–February, inside a forest mask, and
  both. With no mask 3–14 % of alerts are 2020 loss at eleven sites; a
  forest mask lifts that to 40–73 % but drops land cleared again from
  fallow. New figure `real-alert-share`; whitepaper section 4.22 and
  finding 23; the recipe moves to section 4.23.
- **How long a clearing stays visible.** `understory-clearing-persistence`
  scores every Hansen loss year from 2001 to 2023 in the 2019–2020 radar
  stack and reports, per site and season, the share of each year's
  clearings that still looks open, with forest cut in 2021–2023 as the
  control. Smallholder clearing fades within a year, frontier pasture
  stays open for decades and managed forest closes over 10–15 years. New
  figure `real-clearing-persistence`; whitepaper section 4.21 and finding
  22; the recipe moves to section 4.22.
- **Loss that opened before the year.** `understory-miss-anatomy` flags
  2020 loss that already looks open in December–February on either
  signal, checks the test against forest cut in later and earlier years,
  and reports the watch's recall on each part. In Riau 37 % of 2020 loss
  opened early and is found 12 % of the time, against 60 % for the rest.
  Whitepaper section 4.20 and finding 21.
- **WorldCover 2021, a year on.** `read_worldcover` takes a year (2020
  v100 or 2021 v200), and `understory-miss-anatomy` reports, for loss
  mapped as tree cover in 2020, the share still tree cover in 2021,
  split by found and missed. Most 2020 loss stays tree cover at every
  site, even clear-cut Pará, so whitepaper section 4.20 now rests its
  Petén explanation on patch size, radar change and the fire record.
- **Where the watch misses.** `understory-miss-anatomy` splits each
  site's 2020 loss by WorldCover 2020 class, patch size and share of the
  cell lost, and counts what the two-signal watch finds in each part. It
  also checks whether clearings were already open before the
  December–February baseline. Petén's low recall comes from large
  patches still mapped as forest that barely change the radar, which
  fits fire better than clearing. Whitepaper section 4.20; the recipe
  moves to section 4.21.
- **A figure for the second signal.** `real-two-signal` shows, for each
  site, the share of 2020 clearings found by a season watch on coherence
  alone and with the VH backscatter drop, with labelled stable forest and
  with no labels. Whitepaper section 4.17.
- **A third signal, tested.** `understory-two-signal-watch` now also reads
  the VV backscatter drop and reports a three-signal watch. It moves mean
  recall from 56.5 % to 57.0 %, helping Riau and the Congo basin and
  costing a few points in conifer and pine. Whitepaper section 4.17.
- **The best no-labels rule so far.** `understory-two-signal-sequential`
  sets each season's threshold on the watched forest over coherence and
  the VH backscatter drop, dropping cells already flagged. Mean recall
  rises from 20 % to 33 % with false alarms at 0.16–0.85 % at every site.
  Whitepaper section 4.19; the recipe moves to section 4.20.
- **The two-signal watch, tested on forest it never saw.**
  `understory-two-signal-held-out` runs the coherence watch and the
  two-signal watch through the east-west held-out test with borrowed and
  self-set thresholds. Mean recall rises from 52 % to 60 % (borrowed) and
  28 % to 34 % (self-set, false alarms 0.2–1.1 % everywhere). Whitepaper
  section 4.18.
- **Watch coherence and backscatter together.** `understory-two-signal-watch`
  ranks each season's VV coherence and VH backscatter drop against stable
  forest and keeps each cell's highest rank, with nothing fitted. Mean
  recall at 1 % false alarms rises from 48 % to 57 %, and the Congo basin
  site, which the paper had called a failure, goes from 23 % to 61 %.
  Whitepaper section 4.17.
- **A self-set season watch that drops what it already flagged.**
  `understory-sequential-calibration` sets each season's threshold on the
  watched forest with no labels, dropping cells flagged earlier in the
  year. Mean recall rises from 20 % to 28 % against the plain self-set
  watch, still well below labelled calibration. Whitepaper section 4.16.
- **One recipe, with what each choice costs.** Whitepaper section 4.20
  pulls sections 4.1–4.15 into a decision table, and a new real-data
  figure, `real-threshold-choice`, shows false alarms and recall for a
  threshold set 50 km away against one set on the watched forest itself.
- **Three ways to fix a borrowed threshold, tested.**
  `understory-matched-calibration` tries matching the calibration sample
  to the watched forest's edges, shifting the threshold by the watched
  forest's typical level, and setting it on the watched forest itself.
  Only the last keeps false alarms at or under 1 % everywhere, and it
  lowers mean recall from 46 % to 29 %. Whitepaper section 4.15.
- **The best recipe, tested on forest it never saw.**
  `understory-held-out` sets the year-end threshold and the season watch
  from 1,000 stable cells in one half of each tile and scores the other
  half. Six sites hold near the 1 % target; at the other six one direction
  gives 2.5–8.2 % false alarms, mostly when the threshold comes from the
  less fragmented half. Whitepaper section 4.14.
- **Where new clearing sits, from public labels.** `understory-frontier`
  measures how much of a year's clearing lies within a band around
  earlier loss, and how much forest that band covers, for 2020 and 2021.
  At the Congo basin site 90 % of clearing lies in 12 % of the forest,
  next to old plots; on frontiers the saving from watching edges first is
  modest, and in managed forest there is none. Whitepaper section 4.13.
- **Thresholds by distance to old clearings, tested on real data.**
  `understory-edge-threshold` sets a separate 1 % threshold in each band of
  distance to loss recorded before 2020. It finds 1–7 points fewer 2020
  clearings at seven of twelve sites and no more at the rest, because
  34–93 % of new clearing lies within about 180 m of earlier loss.
  Whitepaper section 4.12.
- **How to set a local threshold, tested on real data.**
  `understory-local-calibration` measures the false alarms a threshold
  gives when it is set from different samples of known-stable forest.
  About a thousand stable cells scattered across a region set it within a
  factor of two of 1 % nearly every time; a block of intact forest, even
  200 km², overshoots three- to eleven-fold at most sites, because false
  alarms come from stable forest next to past clearing. Whitepaper
  section 4.11.
- **A season watch, tested on real data.** `understory-season-watch` ranks
  each season's coherence against its own stable forest and flags a cell
  by its most unusual season. At 1 % false alarms it roughly doubles
  recall where clearing is seasonal or small (Mosquitia 11 % to 24 %, the
  Congo basin 6 % to 23 %) and costs 0–8 points where clearing is
  wholesale. Whitepaper section 4.10.
- **Reading along lines, tested on real data.** `understory-line-reading`
  asks whether averaging coherence along 5-cell lines finds narrow
  clearings such as roads better than one cell at a time. Across twelve
  sites it does not beat a plain 3 × 3 average: cells 5–30 % cleared on a
  thin line of loss are found about 11 % of the time against 9 % one at a
  time, and wholly cleared cells lose recall. Whitepaper section 4.9.
- **Twelve real sites, and a story for the whitepaper.** Nine more 1°
  tiles (Indonesia, DR Congo, Bolivia, Alberta, Sweden, Georgia, Honduras,
  Guatemala) run through the same analysis; `understory-public-summary`
  writes the cross-site table. Wholesale clearing is found (Sep–Nov AUC
  0.92–0.98 at seven sites); the Congo basin, Petén and Mosquitia are
  failure or timing cases. The whitepaper gains a "Why this matters"
  section, section 4.8, and a review of published work on
  trafficking-linked forest loss and unmapped roads, tied to the measured
  results at area level.
- **First real NISAR check, run on your own computer.**
  `scripts/nisar_first_look.sh <site>` reads the Earthdata login from
  `~/.netrc`, finds 12-day NISAR GUNW pairs over a public-coherence tile,
  builds an 80 m HH stack, and runs `understory-lband check`, which labels
  each cell with the C-band analysis's classes and writes L-band class
  coherence beside the C-band value and the λ² upper bound. No NISAR result
  is claimed yet; the code is tested on synthetic stacks only.
- **Cross-site transfer, on real data.** `understory-public-transfer` fits
  the coherence, backscatter and combined models at one or two sites and
  tests them at the third. In September–November a coherence model ranks
  clearings at AUC 0.92–0.97 at a new site and, with a threshold set on
  local stable forest, finds 62–86 % of them; the threshold carried from
  the fitting site gives 0.01–90 % false alarms. Results in
  `results/public-coherence/transfer-{fall,summer}.json`; whitepaper
  section 4.6.
- **Coherence against backscatter, on real data.** `read_gssic` decodes the
  data set's seasonal backscatter (`AMP`, terrain-flattened γ0 in dB), and
  `understory_core.public_fusion` compares coherence, VH + VV backscatter
  and both on the 2020 clearings, fitted on one half of each tile and
  scored on the other. In September–November, recall at 1 % false alarms
  in Oregon is 67–82 % with coherence against 37–40 % with backscatter; in
  Pará backscatter matches or beats coherence; the combination has the
  highest AUC in all 12 cases. New whitepaper section 4.5.
- **Real recall on partial clearings.** `detection.by_loss_share` keeps the
  1 %-false-alarm threshold and reports recall by the share of each cell
  cleared in 2020. In September–November, cells 75–100 % cleared are found
  72–85 % of the time; cells 30–50 % cleared, 12–21 %. New paper figure
  `real-partial-clearing`, embedded in the working paper.
- **Working paper** (`docs/WHITEPAPER.md`): the code, the real C-band
  results and the synthetic benchmarks, each tagged REAL, SYNTHETIC or
  PREDICTION, and what they offer the NISAR community. `make paper` now
  checks that the figure embedded in it matches the reports.
- **Real detection scores.** `understory-public-coherence` adds a
  `detection` block per site: how well one 12-day seasonal coherence value
  separates 2020 clearings from stable forest and from the cleared-later
  control (AUC, and recall at 1 % and 0.1 % false alarms). In
  September–November the AUC is 0.96–0.97 at all three sites, with 62–81 %
  recall at 1 % false alarms.
- `v1-physics` 0.2.0: `direction: loss | gain | both`. The default stays
  `loss`, so existing runs score the same. `gain` and `both` flag coherence
  above the prediction, which is how real clearings show at C-band.
  New `synthetic-gain` benchmark (`make gain-bench`, a CI gate) at levels
  measured from real Sentinel-1 data: loss-only finds 0 of 3 planted
  clearings, two-sided finds 2 of 3 with no false positive; the clearing
  planted at 0.20 coherence stays under 3 sigma and is missed. The
  geometry-stress scene keeps 1.0 / 1.0 when read in both directions.
- **First real-data results.** `understory-public-coherence` measures
  Sentinel-1 (C-band) coherence by land cover and by forest-loss history
  for four sites, from the Global Seasonal Sentinel-1 Interferometric
  Coherence data set, ESA WorldCover 2020 and Hansen GFC v1.11; no sign-in.
  Results in `results/public-coherence/`, with the paper figure
  `real-clearing-coherence`. Clearing raised coherence in all three sites
  with enough clearings, so the loss-only `v1-physics` statistic cannot see
  it at C-band. Nothing here is an L-band result.
- Kill criteria on synthetic benchmarks no longer report PASS or FAIL. Each
  criterion reports SYNTHETIC with no verdict, keeping the status the same
  numbers would have given as `scaffold_status`, and the table prints no
  "thesis alive" line for a synthetic run.
- Docs audit: synthetic results are labelled as synthetic wherever they
  appear, minimum-area figures are restated as cluster-minimum filter floors,
  the v0 priors are labelled uncited placeholders, and gate statuses in
  `docs/RESEARCH.md` are restated to match the evidence.
- `understory-paper`: paper figures drawn only from benchmark reports
  (detector comparison, implanted-clearing detectability, threshold sweep,
  per-polygon evidence), each with its plotted values as CSV and the sha256
  of its inputs; Croissant 1.0 metadata for the benchmarks with
  responsible-AI fields (`paper/rai.yaml`). `make paper` is a CI step, and
  `make geometry-bench` now writes the per-polygon evidence report.
- `docs/PAPER.md`: what the preprint and a datasets-track submission need,
  and where each piece comes from in the repository.
- `understory-evidence`: per-polygon coherence evidence (inside, ring,
  contrast, prediction, residual, onset) for labels, detections or any
  polygons, as JSON and long-format CSV with provenance (METHODOLOGY §4d).
- Methodology version in reports is 0.1.9; a test now keeps it equal to the
  document's.
- `understory-priors fit`: re-fits per-class tau, zero-lag ceiling and the
  environmental term from a coherence stack, with the estimator bias removed,
  and writes a versioned prior set with a gate-4 verdict (METHODOLOGY §3c).
  `v1-physics` loads one with `priors:` and records its version in every
  report. `make priors-bench` is a CI gate.
- `priors/v0-literature-priors.yaml`: the built-in priors as a file
  (uncited placeholder values pending citation or fitting).
- `l2_products`: `bounds_crs` lets callers pass bounds in any CRS (e.g. a
  lon/lat box); a miss now raises `BoundsOutsideGranuleError`, a `ValueError`
  subclass, so callers can tell no coverage from bad arguments.
- `understory-inject`: plants clearings of known size, shape, sub-pixel fill
  and recovery into any stack and reports detection probability, minimum
  detectable area and a threshold sweep with background false alarms
  (METHODOLOGY §4c). `make injection-bench` is a CI gate.
- OPERA DIST-ALERT reader (`understory_core.opera_dist`): S1 and HLS status
  and date layers, status table from the producer's source, alert polygons
  split by date, AOI clip, cross-tile merge, CMR link selection.
- `reference-replay` detector: DIST-ALERT-S1 scored through the harness on
  the same labels as the L-band detectors; `make reference-bench` is a CI
  gate with known answers.
- DIST-ALERT-HLS alerts import as label records (`understory_labels.opera`,
  `scripts/import_opera_labels.py`); `scripts/fetch_opera_dist.py` downloads
  the two layers needed, newest granule per tile, with Earthdata credentials.
- Benchmark configs may name detector folders relative to the config file.
- `v1-physics` detector: coherence normalized by each pair's geometric and
  temporal decorrelation before the robust baseline, scored against an
  estimator-variance null (METHODOLOGY §3b). Registered beside `v0-filters`;
  both share one filter pipeline.
- Per-pass diagnostics in every benchmark report (passes suppressed by the
  scene guard, candidate fraction per pass).
- Geometry-stress synthetic benchmark and `understory-compare`; CI now fails
  if v1 stops holding on the stressed stack or v0 stops being stressed.
- Synthetic scenes can carry per-pair geometry, missed acquisitions and
  finite-look speckle (complex-look simulation), with legacy scenes unchanged.
- `docs/BUILD_PLAN.md`: industry research (EUDR timeline, OPERA DIST-ALERT-S1,
  published S1 coherence results) and the staged plan this work follows.
- `understory_core.l2_products`: GSLC pair coherence at the GSLC's own posting
  (5 m to 10 m), for events too small for GUNW's 20 m coherence, and a GCOV
  backscatter reader. Both walk the product tree and can read only a window of
  a frame. GSLC coherence assumes topographic phase is already compensated;
  confirm on a real pair before reporting numbers from it.

## v0.2.0 — 2026-07-30

First production-shaped cut: the full pipeline runs end-to-end on synthetic
data in CI, every real-data interface is implemented and tested, and the
operational tooling (watching, containerized runs, capacity gates) exists.
No real-granule benchmark numbers yet — the Amazon AOI still awaits archive
backfill; nothing in this release claims otherwise.

### Pipeline

- Real NISAR discovery against ASF/CMR (GUNW pairs, three calibration tiers),
  with retry/backoff on transient search failures.
- GUNW coherence ingest: HDF5 product-tree walker, cached Earthdata retrieval
  with integrity checks (size + catalog MD5 when published).
- `CoherenceStack.build` for real GUNW series: per-frame alignment, AOI clip,
  Zarr persistence; memory-bounded tiled evaluation (`tiling.py`) with
  tiled-vs-untiled bit-identity tests.
- Forest (ESA WorldCover), terrain (DEM slope), and ERA5 weather joins from
  local rasters/tables; validity masks honored end-to-end.
- Scene-wide anomaly guard: passes whose anomalous fraction exceeds 10% are
  suppressed as environmental (weather/ionosphere) before persistence
  filtering — the diffuse-vs-bounded separation, enforced without weather data.

### Benchmark & science

- Kill criteria as code: PASS / FAIL / INSUFFICIENT_DATA verdict embedded in
  every report; synthetic passes marked "scaffolding, not a claim" (since
  replaced: synthetic runs now give no verdict, see Unreleased).
- Confidence calibration table (per-score-bin confirm rate + ECE) in every
  report.
- Width- and fill-aware minimum-detectable-size sweep. v0 synthetic floors:
  ~3.7 ha at full fill, which is the 12-pixel cluster minimum at ~55 m
  pixels (a filter floor, not a measured detection limit); nothing detected
  at 25% sub-pixel fill. On synthetic data, dilution, not cluster support,
  binds for narrow features.
- Publishable Markdown report generation from machine-readable results.
- Benchmark label collections scaffolded: Pará (Imazon/IBAMA), eastern
  woodland (controlled disturbances), mining.

### Operations

- `understory-watch`: cron-able per-AOI coverage watch with state files and
  exit-code signaling.
- Docker runner image (uv-based, creds mounted at runtime), built in CI.
- Capacity harness (`understory-perf`): load/latency gates sized for CI,
  measured results in `docs/PERFORMANCE.md`; exit status is the ship call.
- Uniform `-v/-vv` logging across CLIs.
- Review viewer (`apps/viewer`) over real pipeline output.

## v0.1.0 — 2026-07-06

Initial scaffold: monorepo (uv + Bun workspaces), package architecture with
import-linter contracts, v0 detector (rolling median/MAD baseline +
persistence/cluster/linearity filters), scoring harness, versioned label
schema with review standard, toy benchmark in CI, methodology and governance
documents.
