# Report and export

The Benchmark report tab, and a button that downloads the alerts.

## Sub-features

Report tab, back to the map, export, the error shown when a file is missing.

## How to get to it (user POV)

"Benchmark report" and "Export alerts.geojson" at the top of the map page.

## Driving it with the browser check

`bun run check:browser --only 'map page'`. Proof: the downloaded file holds the same ids,
scores and shapes as the pipeline's file; made-up runs say "NONE (SYNTHETIC DATA)";
a missing report shows an error with the file's name.

## Gotchas

- The map is hidden while the report shows, and has to be told its size again when
  it comes back. The check compares the map's size with the space it
  should fill.
