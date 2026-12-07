#!/usr/bin/env bash
# run_matrix.sh: both backends in parallel, one lane each (native on core 2, jvm on core 3), every mode 4 min, sample every 60 s.
# Run it through quiet_build.sh:  HEAVY_CPUS=2,3 NEED_GB=4 .notes/bench/tools/quiet_build.sh .../run_matrix.sh
# Envs: uv projects native/ and jvm/ here; venvs and databases under ~/build-scratch/churn-space-20261026.
B=$HOME/build-scratch/churn-space-20261026; R=$(cd "$(dirname "$0")" && pwd); SECS=${SECS:-240}; mkdir -p "$R/results"
lane() {  # lane BACKEND CORE
  local BK=$1 CORE=$2
  for SPEC in gb-node gb-edgefirst sql-node sql-edgefirst docs-doc gbnp-node gb-node:300; do
    M=${SPEC%%:*}; N=${SPEC##*:}; [ "$N" = "$SPEC" ] && N=30; TAG=$BK-$M; [ "$N" != 30 ] && TAG=$TAG-n$N
    KEEP=""; case "$TAG" in native-gb-node|jvm-gb-node|native-docs-doc) KEEP=--keep;; esac
    UV_PROJECT_ENVIRONMENT=$B/venv-$BK taskset -c "$CORE" uv run --frozen --project "$R/$BK" python -I "$R/churn.py" --mode "$M" --nodes "$N" \
      --db-path "$B/db-$TAG" --out "$R/results/$TAG.jsonl" --seconds "$SECS" --sample-s 60 $KEEP > "$B/runs/$TAG.log" 2>&1
    echo "$(date -u +%FT%TZ) $TAG exit=$?" >> "$R/results/lane-$BK.log"
  done
  touch "$R/results/lane-$BK.done"
}
rm -f "$R"/results/lane-*.done; lane native 2 & lane jvm 3 & wait
