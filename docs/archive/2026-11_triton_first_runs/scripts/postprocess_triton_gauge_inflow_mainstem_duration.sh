#!/bin/bash
# Post-process the Cahaba main-stem storm-duration runs (RP100_D6h, RP100_D96h),
# the same steps as the five 24-hr cases:
#   1. extract each case from cahaba_ms_duration_results.tar.gz into its own folder (+ its logs)
#   2. analyze_triton_gauge_inflow_mainstem.py   (run end, section flows, edges, seams -> review/)
#   3. export_triton_gauge_inflow_mainstem_maps.py (max depth / WSE GeoTIFF, extent -> maps/)
#   4. check_triton_gauge_inflow_mainstem_ratings.py (USGS rating check -> review/)
#   5. compare_triton_gauge_inflow_mainstem_cases.py --out comparison_7cases
# Nothing is overwritten: a case folder or output folder that exists stops the script.
# Usage (from the project root):  bash docs/archive/2026-11_triton_first_runs/scripts/postprocess_triton_gauge_inflow_mainstem_duration.sh
set -euo pipefail
PY=~/miniforge3/envs/Synthetic_Storm/bin/python
RES=docs/archive/2026-11_triton_first_runs/triton_outputs
TAR=$RES/cahaba_ms_duration_results.tar.gz
CASES="RP100_D6h RP100_D96h"

[ -f "$TAR" ] || { echo "missing $TAR (download it from <TRITON_HPC_DIR>)"; exit 1; }
[ -e "$RES/comparison_7cases" ] && { echo "$RES/comparison_7cases exists; not overwriting"; exit 1; }
for c in $CASES; do [ -e "$RES/$c" ] && { echo "$RES/$c exists; not overwriting"; exit 1; }; done

LOGS=$(mktemp -d)
tar -xzf "$TAR" -C "$LOGS" logs_cahaba_ms
for c in $CASES; do
  mkdir -p "$RES/$c/logs_cahaba_ms"
  tar -xzf "$TAR" -C "$RES/$c" --wildcards "build/output/cahaba_ms_D*_${c}_huv/*"
  for f in "$LOGS"/logs_cahaba_ms/*.out; do
    if grep -aq "RUN=${c}_huv " "$f"; then cp --update=none "$f" "${f%.out}.err" "$RES/$c/logs_cahaba_ms/"; fi
  done
  echo "$c: $(find "$RES/$c/build" -type f | wc -l) files, $(ls "$RES/$c/logs_cahaba_ms" | wc -l) logs"
done

for c in $CASES; do
  echo "=== $c ==="
  $PY docs/archive/2026-11_triton_first_runs/scripts/analyze_triton_gauge_inflow_mainstem.py --case "$c" --run "${c}_huv" | tail -40
  $PY docs/archive/2026-11_triton_first_runs/scripts/export_triton_gauge_inflow_mainstem_maps.py --case "$c" --run "${c}_huv" | tail -15
  $PY docs/archive/2026-11_triton_first_runs/scripts/check_triton_gauge_inflow_mainstem_ratings.py --case "$c" --run "${c}_huv" | tail -15
done
$PY scripts/06_analysis/compare_triton_gauge_inflow_mainstem_cases.py --out "$RES/comparison_7cases"
