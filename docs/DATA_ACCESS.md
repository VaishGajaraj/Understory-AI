# Data access

## NISAR (main input)

NISAR is a NASA and Indian (ISRO) radar satellite. Its processed L2 products are free and public, served by the Alaska Satellite Facility (ASF) DAAC from AWS (us-west-2).

1. Make a free NASA Earthdata account: https://urs.earthdata.nasa.gov/
2. Put your login in `~/.netrc`:
   ```
   machine urs.earthdata.nasa.gov login <username> password <password>
   ```
3. Searching uses `asf_search`. You need a login to download, not to search.

**Run in the same region.** The archive holds hundreds of terabytes. The pipeline reads straight from S3 on a virtual machine in us-west-2, and pulls only the coherence layer out of each granule (one archive file). Coherence is how alike two radar images of the same spot, taken days apart, are. Downloading slows every experiment, so do it only for spot checks. v0 downloads whole granules into a local cache, keyed by granule id, with each file's size and MD5 checked against the catalog (`uv run understory build-stack ...`). Reading only the needed parts from S3 is still the production goal.

**Quality tiers.** Use `provisional` (`NISAR_L2_GUNW_PROVISIONAL_V1`) for current engineering runs. Re-run final results on `validated` (`NISAR_L2_GUNW_V1`) once it covers your area. Do not mix BETA and PROVISIONAL images in one time series: a change in processing can look like a change on the ground. Check coverage with the supported command (inventory needs no login and supports `--json`):

```bash
uv run understory inventory benchmarks/amazon-para/aoi.yaml --tier provisional
uv run understory inventory benchmarks/amazon-para/aoi.yaml --tier validated --json
```

After picking a covered frame from that output, build one 20 m series for it:

```bash
uv run understory build-stack benchmarks/amazon-para/aoi.yaml \
  --tier provisional --resolution-m 20 --polarization HH \
  --track <track> --frame <frame> --out data/scratch/amazon-para.zarr
```

## Extra inputs

- **ERA5** (rain and wind, used as weather inputs to the baseline model): needs a Copernicus CDS account and `cdsapi`. Save the average over the AOI (area of interest) to CSV/NetCDF with columns `time,precip_mm,wind_ms`, then pass it to `understory_core.masks.weather_series`. This keeps CI (the automatic tests) offline.
- **ESA WorldCover** (forest mask): public S3 / ESA downloads, no login. Class 10 = tree cover. Local GeoTIFF → `scripts/apply_masks.py --landcover ...`.
- **Copernicus DEM** (terrain mask; a DEM is a height map of the ground): public, via OpenTopography or AWS Open Data. Local GeoTIFF → `scripts/apply_masks.py --dem ...`.

## OPERA DIST-ALERT (reference alerts and labels)

The same Earthdata login downloads OPERA DIST-ALERT layers (NASA's ready-made
ground-change alerts). You need only two layers per granule (STATUS and DATE), and only
the newest granule per MGRS tile (a standard map grid square) in the period:

```
uv run python scripts/fetch_opera_dist.py --aoi benchmarks/<aoi>/aoi.yaml \
    --product S1 --start 2026-06-01 --end 2026-08-31 --out benchmarks/<aoi>/data/dist-s1
```

S1 (Sentinel-1) layers feed the `reference-replay` detector (`granule_dir: data/dist-s1`).
HLS layers become label records with `scripts/import_opera_labels.py`. If the
catalog short name has changed, the script prints the current one.

## Watch item: OPERA

NASA OPERA makes free, ready-to-use ground-change products from Sentinel-1 (a free European radar satellite) and, later, NISAR. If an official NISAR ground-change product comes out, this project should **build on it, not compete with it**: free government processing is a gift. Until then, GUNW coherence stacks (NISAR image pairs piled up over time) stay the v0 input. Follow releases on the [OPERA project pages](https://www.jpl.nasa.gov/go/opera/) and ASF's OPERA collections; record status changes in [`ARCHIVE_STATUS.md`](ARCHIVE_STATUS.md).

## Keeping costs down

A full benchmark run over two regions should cost tens of dollars, not thousands. A mid-size virtual machine in us-west-2 with a few hundred GB of scratch disk is enough. v0 needs no GPU.
