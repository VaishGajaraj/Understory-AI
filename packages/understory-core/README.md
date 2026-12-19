# understory-core

Basic NISAR data handling, not tied to any one use. NISAR is a NASA and Indian radar satellite. The same code works for a forest in Pará, a road or utility strip in Texas, or a building site anywhere. This should be the plainest, best-tested code in the project.

## Modules

- `aoi` — areas of interest (AOIs): the patches of land to watch (shape + details)
- `discovery` — searches for NISAR GUNW files (NISAR's processed image pairs) through `asf_search`; handles quality tiers, keeps only 12-day pairs, groups by frame
- `ingest` — downloads granules (archive files) into a local cache and pulls the coherence layer out of the GUNW HDF5 file. Coherence is how alike two radar images of the same spot, taken days apart, are.
- `stack` — `CoherenceStack.build` / `open`: cuts each pair to the AOI, lines them up on one grid, writes Zarr
- `masks` — adds forest (WorldCover), terrain (DEM slope) and ERA5 weather data from local files

## Command line

- `uv run understory inventory <aoi.yaml> --tier <tier>` — checks coverage and how often images come (no login needed to search)
- `uv run understory build-stack ...` — search → fixed frame series → Zarr
- `scripts/apply_masks.py` (repo root) — adds forest and terrain masks to an existing stack (`valid` variable)
