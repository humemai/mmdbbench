#!/usr/bin/env bash
# REMOVE WHEN: the layer-2 timed stage is decided in ../../../DECISIONS.md. Built 2026-10-26.
# run_l2.sh smoke|prep: layer 2 (the Python/SQL user layer) of the vector quantization study, UNTIMED part. Per cell x arm x wheel (native `arcadedb`, JVM `arcadedb-jvm`): one build process, one query process in a fresh interpreter (l2_arm.py).
# A step is done when its log has a RESULT line and the closing marker (BUILD ok / QUERY ok); done steps are skipped on a rerun; 3 failed steps in a row stop the run (exit 3). Logs keep stderr.
# Cores come from the caller: tools/quiet_build.sh (HEAVY_CPUS=0-3, never 6,7) or `taskset -c 0-3` for the smoke. Env: CELLS (default: sift128-100000, dbpedia-openai3-256/768/1536-100000; a cell whose data does not exist yet is skipped with a TODO line), WHEELS ("native jvm"),
# ARMS (default NONE INT8 BINARY PQ<dim/16> PQ<dim/8> PQ<dim/4>), BENCH_HEAP (JVM wheel -Xmx; default 2g below dim 768, 4g from 768 up), NQ, KEEP_DB=1, OUT.
set -uo pipefail; . "$(dirname "$0")/env.sh"
MODE=${1:?smoke|prep}
case $MODE in smoke) CELLS=${CELLS:-sift128-10000}; OUT=${OUT_SMOKE:-$SC/layer2-out-smoke-20261106};; prep) : ;; *) echo "usage: $0 smoke|prep" >&2; exit 2;; esac
[ -z "${CELLS:-}" ] && CELLS="sift128-100000 dbpedia-openai3-256-100000 dbpedia-openai3-768-100000 dbpedia-openai3-1536-100000"   # a cell without data is skipped with a TODO line
WHEELS=${WHEELS:-"native jvm"}; mkdir -p "$OUT"; bad=0; KEEP_DB=${KEEP_DB:-0}
step() {   # step TAG MARKER CMD...
  local tag=$1 marker=$2; shift 2
  [ -e "$OUT/$tag.done" ] && { echo "skip $tag (done)"; return 0; }
  mkdir -p "$(dirname "$OUT/$tag")"; echo "$(date +%H:%M:%S) start $tag"; "$@" > "$OUT/$tag.log" 2>&1; local rc=$?
  if [ $rc -eq 0 ] && grep -q '^RESULT' "$OUT/$tag.log" && grep -q "$marker" "$OUT/$tag.log"; then touch "$OUT/$tag.done"; bad=0; echo "$(date +%H:%M:%S) ok $tag"; return 0; fi
  bad=$((bad + 1)); echo "FAILED $tag rc=$rc (log $OUT/$tag.log), $bad in a row" >&2
  [ "$bad" -ge 3 ] && { echo "3 steps in a row without a result: stopping" >&2; exit 3; }
  return 1
}
for c in $CELLS; do
  D=$DATA/$c; [ -e "$D/gt.npy" ] || { echo "no data for $c (TODO: prepare with ../prep_data.py)" >&2; continue; }
  export BENCH_HEAP=${BENCH_HEAP:-}; dim=$(l2_dim "$c"); S1=$((dim / 16)); S2=$((dim / 8)); S3=$((dim / 4)); heap=${BENCH_HEAP:-2g}; [ -z "${BENCH_HEAP:-}" ] && [ "$dim" -ge 768 ] && heap=4g; export BENCH_HEAP=$heap
  for arm in ${ARMS:-NONE INT8 BINARY PQ$S1 PQ$S2 PQ$S3}; do
    for kind in $WHEELS; do
      db=$WORK/$c/$kind-$arm
      step "$kind/$c/$arm.build" "BUILD ok" l2_py "$kind" "$L2/l2_arm.py" build "$arm" "$D" "$db" || continue
      if step "$kind/$c/$arm.query" "QUERY ok" l2_py "$kind" "$L2/l2_arm.py" query "$arm" "$D" "$db"; then [ "$KEEP_DB" = 1 ] || rm -rf "$db"; fi
    done
  done
done
mkdir -p "$L2/results/$MODE"; for m in "$OUT"/*/*/*.done; do cat "${m%.done}.log"; done 2> /dev/null | grep -h '^RESULT {' | sed 's/^RESULT //' > "$L2/results/$MODE/results.jsonl"
echo "ALLDONE mode=$MODE out=$OUT results=$L2/results/$MODE/results.jsonl"
