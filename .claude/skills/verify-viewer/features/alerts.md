# Alert list and map

A list of the run's alerts beside a map of them. Opening one shows its details.

## Sub-features

Sort by score or date, filter by status, arrow keys (or `j` and `k`), label layer
on and off, click an alert on the map.

## How to get to it (user POV)

Open `/`. For another run, add `?report=<path>&labels=<path>`.

## Driving it with the browser check

`bun run check:browser --only 'map page'`. Proof: the alert's id appears in
`.inspector-id` on the right, whichever way it was opened.

## Gotchas

- The toy run has one alert, too few to test a list. The check uses the
  `synthetic-reference` run, which has three.
- No alert in that run is a `candidate`, so that filter is only checked on an empty
  list.
- The arrow keys move the map, not the list, while the map has focus.
- The label layer switch has no step yet.
