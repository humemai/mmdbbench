#!/usr/bin/env bash
# REMOVE WHEN: the verdict of native-tx-glue-ab-laptop-20261104 is posted on ArcadeData/arcadedb-python PR 226 and folded into DECISIONS / BACKLOG-bindings (rank 3).
# run.sh NATIVE_WHEEL: probe_tx.py on one native wheel, UNTIMED (MEASURE 0), one fresh process pinned to cores 8-15 (CORES.md heavy lane: start only through MEASURE-QUEUE.txt / quiet_build, never by hand on the laptop). Run it once on the main CI wheel and once on the PR 226 CI wheel to compare.
# Env: OUT (default $H/out-<UTC date>-<wheel tag>), WORK (default ~/build-scratch/tmp/native-tx-glue-probe), CPUS (default 8-15, only 8..15), PYV=3.12, NP=2.5.4, UVOFF=--offline, PROBE_REPS_SCALE, PROBE_SMOKE=1.
# Exit 0 only if the process exits 0, prints DONE with failed=0 and at least 12 CHECK ok=1 lines. Exit 2: bad arguments.
set -u
H=$(cd "$(dirname "$0")" && pwd)
[ $# -eq 1 ] || { echo "usage: run.sh NATIVE_WHEEL" >&2; exit 2; }
W=$(realpath "$1") || exit 2
[ -s "$W" ] || { echo "run.sh: missing wheel $W" >&2; exit 2; }
case $(basename "$W") in arcadedb-*-py3-none-*.whl) ;; *) echo "run.sh: $W is not an arcadedb-<v>-py3-none-<platform>.whl (the native distribution)" >&2; exit 2;; esac
PYV=${PYV:-3.12}; NP=${NP:-2.5.4}; UVOFF=${UVOFF---offline}; CPUS=${CPUS:-8-15}
IFS=, read -r -a parts <<< "$CPUS"
for p in "${parts[@]}"; do
  lo=${p%-*}; hi=${p#*-}
  case $lo$hi in *[!0-9]*|"") echo "run.sh: bad CPUS item '$p'" >&2; exit 2;; esac
  if [ "$lo" -lt 8 ] || [ "$hi" -gt 15 ] || [ "$lo" -gt "$hi" ]; then echo "run.sh: CPUS=$CPUS: only cores 8-15 are allowed (CORES.md)" >&2; exit 2; fi
done
command -v uv > /dev/null && command -v taskset > /dev/null || { echo "run.sh: uv or taskset missing" >&2; exit 2; }
TAG=$(sha256sum "$W" | cut -c1-8)
OUT=${OUT:-$H/out-$(date -u +%Y%m%d)-$TAG}; WORK=${WORK:-$HOME/build-scratch/tmp/native-tx-glue-probe}
mkdir -p "$OUT" "$WORK" || exit 2
sha256sum "$W" > "$OUT/WHEEL.sha256"
UVA=(); [ -n "$UVOFF" ] && UVA+=("$UVOFF")
env -u ARCADEDB_NATIVE_LIB -u PYTHONPATH -u ARCADEDB_BACKEND -u ARCADEDB_NATIVE_ISOLATE_ARGS -u ARCADEDB_JVM_ARGS PYTHONHASHSEED=0 BENCH_WORK="$WORK" \
  timeout 900 taskset -c "$CPUS" nice -n 0 uv run "${UVA[@]}" --no-project --python "$PYV" --with "$W" --with "numpy==$NP" python -I "$H/probe_tx.py" > "$OUT/probe.log" 2>&1 < /dev/null
st=$?
rc=0
[ "$st" -eq 0 ] || { echo "FAIL exit $st (see $OUT/probe.log)"; rc=1; }
grep -q '^DONE .* failed=0' "$OUT/probe.log" || { echo "FAIL no DONE line with failed=0"; rc=1; }
[ "$(grep -c '^CHECK .* ok=1' "$OUT/probe.log")" -ge 12 ] || { echo "FAIL fewer than 12 CHECK ok=1 lines"; rc=1; }
grep -E '^(ENV|PATH|RESULT|SPLIT|CHECK|DONE) ' "$OUT/probe.log" > "$OUT/SUMMARY.txt"
echo "summary: $OUT/SUMMARY.txt (rc $rc)"
exit $rc
