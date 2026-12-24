# Marks

A reviewer marks an alert confirmed or rejected, and the browser remembers it.

## Sub-features

Confirm, reject, the `c` and `x` keys, "clear" for all marks.

## How to get to it (user POV)

Open an alert, then press Confirm or Reject on the right.

## Driving it with the browser check

`bun run check:browser --page map`. Proof: the status word in `.inspector-title`
is the same after a reload, and goes back to the label's own status after clear.

## Gotchas

- Pressing the same button twice takes the mark off.
- Marks belong to one run. Rerunning the benchmark gives a new run time, so old
  marks are dropped on purpose.
- The `c` and `x` keys have no step yet.
