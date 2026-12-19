# understory-detect

The science layer. It tells ground damage caused by people apart from natural drops in coherence over time in NISAR data. Coherence is how alike two radar images of the same spot, taken days apart, are; it also falls naturally, for example when leaves move.

## Modules

- `interface` — the plug-in `Detector` protocol. The interface matters more than how good the first detector is: it lets rival methods compete on the same benchmark (standard test).
- `baseline` — the v0 model of expected coherence: a rolling average and spread for each pixel and season, robust to outliers, adjusted for land cover and recent rain.
- `filters` — the three v0 false-alarm filters, cheapest first: the change must last across passes, flagged pixels must cluster together, and shape (long, thin shapes like roads and trails are favoured).
- `events` — groups the anomaly pixels that pass the filters into separate detection events (shapes with date windows and scores).
- `detectors` — the built-in detectors and the name list the command line looks them up in. `v0-filters` is the easy-to-read reference method.
- `scoring` — the benchmark harness: event-level precision, recall and F1 with stated distance and time limits for a match, detection delay, lead time over optical (camera) alerts, and curves of the smallest size it can detect. Every run writes a report a program can read.
- `cli` — `understory-bench <config.yaml>` runs a full benchmark from start to finish.

Machine learning comes in at v1 only if the benchmark shows it beats the filters. The project's credibility rests on a clear method that a doubtful remote-sensing reviewer can check.
