# Plot list and map

A buyer's plots, coloured by what a reviewer should do next.

## Sub-features

List, filters, search, arrow keys, map clicks, one sheet per plot, a link that opens
on one plot, printable report, CSV.

## How to get to it (user POV)

Open `/?screen=<path to plots.geojson>`. Add `&plot=<id>` to open on one plot.

## Driving it with the browser check

`bun run check:browser --only 'plot page'`. Proof: the sheet's title, status and loss
figures match the file; the address follows the open plot; clicking a shape on the
map opens it, even when a search is hiding it from the list.

## Gotchas

- The address names no plot until someone picks one. That is on purpose.
- The map moves a moment after a plot is picked, so wait before clicking on it again.
- The dev server serves only `plots.html` and `plots.csv` by name, so a screen's files
  must keep those names.
