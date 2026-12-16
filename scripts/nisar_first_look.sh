#!/usr/bin/env bash
# First look at real NISAR data for one public-coherence site, on your own computer.
#
#   scripts/nisar_first_look.sh [site] [start] [end]
#
# Uses your NASA Earthdata login from ~/.netrc (machine urs.earthdata.nasa.gov).
# This script never asks for, prints or stores a password.
# Writes results/nisar/<site>.json, a small file with no credentials in it.
set -euo pipefail

SITE="${1:-oregon-coast-range}"
START="${2:-2026-10-21}"          # first acquisitions in the validated release
END="${3:-$(date +%F)}"
TIER="${TIER:-validated}"         # set TIER=provisional for June to October 2026
WORK="data/nisar/${SITE}"
mkdir -p "${WORK}" results/nisar

echo "1/4 Checking your setup (Earthdata entry in ~/.netrc)"
uv run understory doctor --require-earthdata --data-dir "${WORK}"

echo "2/4 Looking for 12-day NISAR pairs over ${SITE} (${TIER}, ${START} to ${END})"
uv run understory-lband aoi "${SITE}" --out "${WORK}/aoi.yaml"
uv run understory inventory "${WORK}/aoi.yaml" --tier "${TIER}" --start "${START}" --end "${END}" \
  | tee "${WORK}/inventory.txt"

echo "3/4 Downloading the pairs and building the coherence stack (this is the slow step)"
uv run understory build-stack "${WORK}/aoi.yaml" --tier "${TIER}" --start "${START}" --end "${END}" \
  --resolution-m 80 --polarization HH --min-pairs "${MIN_PAIRS:-2}" \
  --cache-dir "${WORK}/granules" --out "${WORK}/stack.zarr" --json | tee "${WORK}/stack.json"

echo "4/4 Comparing L-band forest coherence with the C-band results"
uv run understory-lband check "${SITE}" --stack "${WORK}/stack.zarr" --out "results/nisar/${SITE}.json"

echo
echo "Done. Send back results/nisar/${SITE}.json and ${WORK}/inventory.txt"
echo "The downloaded granules are in ${WORK}/granules; delete them when you are finished."
