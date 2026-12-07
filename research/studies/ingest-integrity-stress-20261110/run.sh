#!/usr/bin/env bash
# REMOVE WHEN: the study (README.md in this folder) is scored and its N per path and wheel is quoted in arcadedb-python#336.
# run.sh: the untimed ingest-integrity stress study on both released wheels (and a candidate pair when IS_CAND_TREE_N / IS_CAND_TREE_J are set), cores 8-11. Rules are in README.md (written before any run).
# One FRESH PROCESS per (arm, path, process index), each running CYCLES_PER_PROC randomized cycles (stress.py); PROCS processes per arm and path make N = PROCS * CYCLES_PER_PROC cycles (300).
# PROC-major: the outer loop is the process index; inside it the path and the arm, both ROTATED by the index, so no arm sits in a fixed slot. The candidate gets the same seeds, so the same plans, as the base.
# Smoke (IS_SMOKE=1, used by test.sh only): 1 process of 2 cycles per arm and path, own output directory with a time suffix; the other IS_* overrides are refused outside smoke.
# Output: results/cells/<arm>-<path>-p<NN>.jsonl (stress.py), .err, .wrap.txt (rc), .waited.txt; results/RUN-INFO.txt; results/score.txt (score.py).
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
IN=${IS_IN:-$HOME/build-scratch/result-transport-ab-pair-release-26.11.1}
TREE_N=$IN/x/native   # unzipped arcadedb-26.11.1-py3-none-manylinux_2_28_x86_64.whl, sha256 3baccb356e5b48425c7d1c7d6f916b3a646a8429cf82ae595bcecdb9e30c8c54 (bindings 2f28a328be, engine a3a5d12457)
TREE_SHA_N=501b5235b5f8d5e26a0715ba3cc54fda1fee7748fe2870b784329e02fba74be9   # find . -type f (no .pyc) | sort | sha256sum | sha256sum
TREE_J=$IN/x/jvm      # unzipped arcadedb_jvm-26.11.1-py3-none-manylinux_2_28_x86_64.whl, sha256 fb88664af2e9a52f0a8099e7b0e3d2bceb03437c1658f4c7fc825777b0db8934
TREE_SHA_J=1f633fd7914aa46dd4f3c4922bb88c30bd804563c873fc60b0b5040554f6db74
PIN=8-11
PYV=3.12; NP=2.5.0; PD=3.0.3; PA=25.0.1; JP=1.7.1
SEED=${IS_SEED:-1}
PATHS="many many_gen many_par cols cols_par arrow arrow_par df df_par vertices edges async_create async_create_par timeseries"
SMOKE=${IS_SMOKE:-0}
if [ "$SMOKE" = 1 ]; then
  PROCS=1; CYCLES=2; OUT=$HERE/smoke-$(date +%Y%m%d%H%M%S); TMO=900
else
  # AMENDMENT 2 (2026-11-10, README): IS_PATHS and IS_RESULTS are allowed in a full run together with IS_AMEND2=1, to re-run only the paths that a later candidate changed, into a results folder of its own
  for v in IS_PROCS IS_CYCLES; do [ -z "${!v:-}" ] || { echo "run.sh: $v is only for IS_SMOKE=1" >&2; exit 2; }; done
  [ -z "${IS_PATHS:-}${IS_RESULTS:-}" ] || [ "${IS_AMEND2:-0}" = 1 ] || { echo "run.sh: IS_PATHS and IS_RESULTS need IS_AMEND2=1 (README amendment 2) outside smoke" >&2; exit 2; }
  CYCLES=25; PROCS=12; OUT=$HERE/${IS_RESULTS:-results}; TMO=3600
  if [ -d "$OUT/cells" ] && [ -n "$(ls "$OUT/cells" 2> /dev/null)" ]; then echo "run.sh: $OUT/cells is not empty: move it aside first (one study, one result folder)" >&2; exit 2; fi
fi
CELLS=$OUT/cells
WORK=${IS_WORK:-$HOME/build-scratch/ingest-integrity-stress-20261110/work}
HEAPMB=$(awk '/MemTotal/{print int($2*0.5/1024)}' /proc/meminfo)
mkdir -p "$CELLS" "$WORK"
[ "$(taskset -c "$PIN" nproc)" = 4 ] || { echo "run.sh: a process pinned to $PIN does not see exactly 4 cpus" >&2; exit 4; }
th() { ( cd "$1" && find . -type f -not -name '*.pyc' -not -path '*/__pycache__/*' | sort | xargs -d '\n' sha256sum | sha256sum | cut -d' ' -f1 ); }
[ "$(th "$TREE_N")" = "$TREE_SHA_N" ] || { echo "run.sh: the native wheel tree $TREE_N does not match its pinned hash $TREE_SHA_N: stop" >&2; exit 2; }
[ "$(th "$TREE_J")" = "$TREE_SHA_J" ] || { echo "run.sh: the JVM wheel tree $TREE_J does not match its pinned hash $TREE_SHA_J: stop" >&2; exit 2; }
ARMS="native jvm"
declare -A TREE=([native]=$TREE_N [jvm]=$TREE_J)
declare -A KIND=([native]=native [jvm]=jvm)
if [ -n "${IS_CAND_TREE_N:-}" ]; then [ -d "$IS_CAND_TREE_N/arcadedb" ] || { echo "run.sh: IS_CAND_TREE_N has no arcadedb package" >&2; exit 2; }; ARMS="$ARMS cand_native"; TREE[cand_native]=$IS_CAND_TREE_N; KIND[cand_native]=native; fi
if [ -n "${IS_CAND_TREE_J:-}" ]; then [ -d "$IS_CAND_TREE_J/arcadedb" ] || { echo "run.sh: IS_CAND_TREE_J has no arcadedb package" >&2; exit 2; }; ARMS="$ARMS cand_jvm"; TREE[cand_jvm]=$IS_CAND_TREE_J; KIND[cand_jvm]=jvm; fi
PATHS=${IS_PATHS:-$PATHS}
busy_sample() { awk '$1 ~ /^cpu(8|9|10|11)$/ { t = 0; for (i = 2; i <= 9; i++) t += $i; tot += t; idle += $5 + $6 } END { print tot, idle }' /proc/stat; }
wait_quiet() { # wait_quiet WAITFILE: the busy share of cores 8-11 over a 3 s window at most 0.05, up to 120 s; the cycles run either way (a correctness cycle does not depend on the load)
  local t0=$SECONDS a b sh
  while :; do
    a=$(busy_sample); sleep 3; b=$(busy_sample)
    sh=$(awk -v a="$a" -v b="$b" 'BEGIN { split(a, x, " "); split(b, y, " "); dt = y[1] - x[1]; di = y[2] - x[2]; printf "%.3f", (dt > 0) ? 1 - di / dt : 1 }')
    if awk -v s="$sh" 'BEGIN { exit !(s <= 0.05) }'; then echo "waited $((SECONDS - t0)) s, last busy share $sh" > "$1"; return 0; fi
    if [ $((SECONDS - t0)) -ge 120 ]; then echo "waited $((SECONDS - t0)) s, never quiet (last busy share $sh)" > "$1"; return 0; fi
  done
}
rotate() { # rotate "a b c" K: the list rotated left by K
  local -a l; read -r -a l <<< "$1"; local n=${#l[@]} k=$(( $2 % ${#l[@]} )) i out=()
  for ((i = 0; i < n; i++)); do out+=("${l[$(( (i + k) % n ))]}"); done
  echo "${out[*]}"
}
FAILED=0
EXPECT=0
runproc() { # runproc ARM PATH PROC
  local arm=$1 path=$2 proc=$3 rc=0 w label wheel tree iso
  local -a deps=()
  label=$(printf '%s-%s-p%02d' "$arm" "$path" "$proc")
  EXPECT=$((EXPECT + CYCLES))
  wheel=${KIND[$arm]}; tree=${TREE[$arm]}; iso=""
  case "$wheel" in native) iso="-Xmx${HEAPMB}m";; jvm) deps=(--with "JPype1==$JP");; esac
  w=$WORK/$label; rm -rf "$w"; mkdir -p "$w"
  wait_quiet "$CELLS/$label.waited.txt"
  ( cd "$w" && env -u ARCADEDB_NATIVE_LIB -u ARCADEDB_BACKEND -u ARCADEDB_JVM_ARGS -u PYTHONPATH PYTHONDONTWRITEBYTECODE=1 ARCADEDB_NATIVE_ISOLATE_ARGS="$iso" \
      taskset -c "$PIN" timeout -k 20 "$TMO" uv run --no-project --python "$PYV" --with "numpy==$NP" --with "pandas==$PD" --with "pyarrow==$PA" ${deps[@]+"${deps[@]}"} \
      python -I "$HERE/stress.py" --tree "$tree" --wheel "$wheel" --path "$path" --proc "$proc" --cycles "$CYCLES" --seed "$SEED" --work "$w/db" --out "$CELLS/$label.jsonl" \
      > "$CELLS/$label.stdout" 2> "$CELLS/$label.err" < /dev/null ) || rc=$?
  printf 'rc=%s\n' "$rc" > "$CELLS/$label.wrap.txt"
  rm -rf "$w"
  [ "$rc" = 0 ] || { echo "run.sh: $label exited $rc" >&2; FAILED=$((FAILED + 1)); }
}
{
  echo "date: $(date -Is)"; echo "host: $(hostname)"; echo "kernel: $(uname -r)"; echo "uv: $(uv --version)"
  echo "trees: native $TREE_N sha $TREE_SHA_N; jvm $TREE_J sha $TREE_SHA_J"
  [ -z "${IS_CAND_TREE_N:-}" ] || echo "candidate native: $IS_CAND_TREE_N tree sha $(th "$IS_CAND_TREE_N")"
  [ -z "${IS_CAND_TREE_J:-}" ] || echo "candidate jvm: $IS_CAND_TREE_J tree sha $(th "$IS_CAND_TREE_J")"
  echo "pin: $PIN, native heap flag -Xmx${HEAPMB}m, arms: $ARMS, paths: $PATHS, procs: $PROCS x cycles: $CYCLES, seed: $SEED, smoke: $SMOKE, per-process limit ${TMO} s"
  echo "python $PYV numpy $NP pandas $PD pyarrow $PA JPype1 $JP"
  for f in run.sh stress.py score.py README.md; do [ ! -e "$HERE/$f" ] || echo "file: $f $(sha256sum "$HERE/$f" | cut -d' ' -f1)"; done
} > "$OUT/RUN-INFO.txt"
for proc in $(seq 0 $((PROCS - 1))); do
  for path in $(rotate "$PATHS" "$proc"); do
    for arm in $(rotate "$ARMS" "$proc"); do
      runproc "$arm" "$path" "$proc"
    done
  done
done
BAD=0
got=$( { cat "$CELLS"/*.jsonl 2> /dev/null || true; } | wc -l)
[ "$got" = "$EXPECT" ] || { echo "run.sh: $got result lines, expected $EXPECT" >&2; BAD=1; }
[ "$FAILED" = 0 ] || { echo "run.sh: $FAILED processes exited nonzero" >&2; BAD=1; }
SMOKEARG=""; [ "$SMOKE" != 1 ] || SMOKEARG=--smoke
uv run --no-project python -I "$HERE/score.py" --results "$OUT" $SMOKEARG > "$OUT/score.txt" 2>&1 || echo "run.sh: score.py exited nonzero, read $OUT/score.txt"
[ "$SMOKE" != 1 ] || uv run --no-project python -I "$HERE/score.py" --estimate "$OUT" > "$OUT/estimate.txt" 2>&1 || true
[ "$BAD" = 0 ] || exit 3
echo "run.sh: done $(date -Is), $EXPECT cycles; table and verdict in $OUT/score.txt"
