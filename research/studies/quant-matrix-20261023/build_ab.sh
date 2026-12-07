#!/usr/bin/env bash
# build_ab.sh CPUS ROUNDS: the build-time A/B. Per round every arm of BARMS (NONE INT8 BINARY PRODUCT) builds an index over the first BN (25,000) SIFT vectors: fresh process, host (no container), heap 2g, pinned to CPUS.
# Arm order: cyclic rotation by round, reversed on odd rounds (every arm meets every position equally often over 2n rounds). Figures: create_index_s, build_graph_now_s, total_index_s (RESULT lines of build_index.py --bench),
# sidecar t0 t1 pkg_c throttle_ms as run_one.sh. Resumable. Scored by score_build.py (tools/ab.py, B = quantized arm, A = NONE). Env: GATE=1 (cool-down gate, stage mode sets it).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"
CPUS=$1; ROUNDS=$2; D=$RES/BUILD/L1; mkdir -p "$D"
read -ra A <<< "$BARMS"; n=${#A[@]}
for k in $(seq 0 "$ROUNDS"); do
  order=(); for i in $(seq 0 $((n - 1))); do order+=("${A[$(( (i + k) % n ))]}"); done
  if [ $((k % 2)) = 1 ]; then rev=(); for x in "${order[@]}"; do rev=("$x" "${rev[@]}"); done; order=("${rev[@]}"); fi
  for arm in "${order[@]}"; do
    F=$D/$arm.build.$k; { [ -s "$F.txt" ] && [ -s "$F.meta" ]; } && continue
    pq_pre; W=$RUNS/build-$k-$arm; rm -rf "$W"; mkdir -p "$W"
    [ -n "${QG:-}" ] && { python3 -I "$QG" 30 900 || true; }
    g0=$SECONDS; if [ "${GATE:-0}" = 1 ]; then while [ "$(temp)" -gt "${GATE_C:-70}" ] && [ $((SECONDS - g0)) -lt "${GATE_CAP_S:-600}" ]; do sleep 5; done; fi; gw=$((SECONDS - g0))
    t0=$(date +%s.%N); p0=$(temp); m0=$(thr "$CPUS")
    BENCH_HEAP=${BUILD_AB_HEAP:-2g} taskset -c "$CPUS" "$H/py.sh" build_index.py --arm "$arm" --n "$BN" --data "$DATA" --out "$W/db" --bench 2>&1 \
      | grep -a -E '^(RESULT|CHECK ok|INFO)|Traceback|Error|Exception' > "$F.txt"; rc=${PIPESTATUS[0]}
    t1=$(date +%s.%N)
    echo "{\"t0\": $t0, \"t1\": $t1, \"pkg_c\": $p0, \"throttle_ms\": $(( $(thr "$CPUS") - m0 )), \"cpus\": \"$CPUS\", \"arm\": \"$arm\", \"n\": $BN, \"rc\": $rc, \"gate\": ${GATE:-0}, \"gate_wait_s\": $gw}" > "$F.meta"
    rm -rf "$W"; echo "$(date +%T) build $arm n=$BN round $k rc=$rc $(grep -a -m1 'RESULT total_index_s' "$F.txt")"
  done
done
