#!/bin/bash
# Post-process the Cahaba main-stem TRITON runs (cahaba_ss).
#   1. extract each case from the downloaded tar into its own folder (results + its logs)
#   2. analyze_triton_gauge_inflow_mainstem.py (maps, section flows, water levels)
# Nothing is overwritten: an existing case folder stops the script.
# Usage (from the project root):
#   bash scripts/05_triton_postprocess/postprocess_triton_gauge_inflow_mainstem.sh <results.tar.gz> <case> [<case> ...]
#   e.g. bash scripts/05_triton_postprocess/postprocess_triton_gauge_inflow_mainstem.sh \
#          data/05_triton_outputs/03150202_Cahaba/gauge_inflow_mainstem/cahaba_ss_RP100_all_results.tar.gz RP100_all
# The tar is made on the HPC from the TRITON directory and holds, per case,
#   build/output/cahaba_ss_<case>/{asc/MH_04_00.out, series/, performance.txt}
#   logs_cahaba_ss/cahaba_ss_<jobid>.{out,err}
set -euo pipefail
PY=~/miniforge3/envs/Synthetic_Storm/bin/python
RES=${RES:-data/05_triton_outputs/03150202_Cahaba/gauge_inflow_mainstem}
TAR=${1:?usage: $0 <results.tar.gz> <case> [<case> ...]}; shift
[ $# -ge 1 ] || { echo "give at least one case"; exit 1; }
[ -f "$TAR" ] || { echo "missing $TAR"; exit 1; }
for c in "$@"; do [ -e "$RES/$c" ] && { echo "$RES/$c exists; not overwriting"; exit 1; }; done

LOGS=$(mktemp -d)
tar -xzf "$TAR" -C "$LOGS" logs_cahaba_ss
for c in "$@"; do
  mkdir -p "$RES/$c/logs_cahaba_ss"
  tar -xzf "$TAR" -C "$RES/$c" --wildcards "build/output/cahaba_ss_${c}/*"
  for f in "$LOGS"/logs_cahaba_ss/*.out; do
    if grep -aq "RUN=${c} " "$f"; then cp --update=none "$f" "${f%.out}.err" "$RES/$c/logs_cahaba_ss/"; fi
  done
  echo "$c: $(find "$RES/$c/build" -type f | wc -l) files, $(ls "$RES/$c/logs_cahaba_ss" | wc -l) logs"
done
for c in "$@"; do
  echo "=== $c ==="
  $PY scripts/05_triton_postprocess/analyze_triton_gauge_inflow_mainstem.py --case "$c" --res "$RES"
done
