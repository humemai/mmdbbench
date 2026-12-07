#!/usr/bin/env bash
# run_screen.sh smoke|full: the resumable runner. One step = one process; a step is done when its log has a RESULT line and the closing marker (BUILD ok / QUERY ok / JV ok / PREP ok);
# (the prep step has no RESULT line: its marker alone counts) done steps are skipped on a rerun (marker file OUT/<step>.done). Logs are never filtered (stderr included). 3 steps in a row without a RESULT line stop the run with exit 3.
# Cores come from the caller: `taskset -c 0-3 bash run_screen.sh smoke` (smoke) or tools/quiet_build.sh (full: it pins HEAVY_CPUS, default 4,5,8-15; never 6,7).
# Env: CELLS="dataset:N:NQ ..." (override; dataset = sift128 | dbpedia-openai3-1536 | dbpedia-openai3-768 | dbpedia-openai3-256, N = 10000 ... 1000000, see prep_data.py; the 768 and 256 cells (2026-10-26, README "Added dimensions") exist for N = 100000 only), ONLY="NONE INT8 ..." (arm filter, names as below), KEEP_DB=1 keeps the ArcadeDB databases.
set -uo pipefail; . "$(dirname "$0")/env.sh"
MODE=${1:?smoke|full}
case $MODE in
  smoke) CELLS=${CELLS:-"sift128:10000:200"}; OUT=${OUT:-$SC/out-smoke}; KEEP_DB=${KEEP_DB:-0};;
  full)  CELLS=${CELLS:-"sift128:10000:1000 sift128:100000:1000 dbpedia-openai3-1536:100000:1000 sift128:1000000:1000 dbpedia-openai3-1536:1000000:1000"}; OUT=${OUT:-$SC/out}; KEEP_DB=${KEEP_DB:-0};;
  *) echo "usage: $0 smoke|full" >&2; exit 2;;
esac
mkdir -p "$OUT"; bad=0
JCPV=$(jcp) || { echo "no jars (is the uv project installed? run: uv sync --project $HERE --frozen)" >&2; exit 4; }
[ -e "$CLASSES/JvScreen.class" ] || bash "$HERE/compile.sh" JvScreen || exit 4
want() { [ -z "${ONLY:-}" ] && return 0; [[ " $ONLY " == *" $1 "* ]]; }
# step TAG MARKER CMD...: run once, check, count bad
step() {
  local tag=$1 marker=$2; shift 2
  [ -e "$OUT/$tag.done" ] && { echo "skip $tag (done)"; return 0; }
  echo "$(date +%H:%M:%S) start $tag"; "$@" > "$OUT/$tag.log" 2>&1; local rc=$?
  if [ $rc -eq 0 ] && { [ "$marker" = "PREP ok" ] || grep -q '^RESULT' "$OUT/$tag.log" 2>/dev/null; } && grep -q "$marker\|PREP present" "$OUT/$tag.log"; then touch "$OUT/$tag.done"; bad=0; echo "$(date +%H:%M:%S) ok $tag"; return 0; fi
  bad=$((bad + 1)); echo "FAILED $tag rc=$rc (log $OUT/$tag.log), $bad in a row" >&2
  [ "$bad" -ge 3 ] && { echo "3 steps in a row without a result: stopping" >&2; exit 3; }
  return 1
}
for cell in $CELLS; do
  IFS=: read -r ds n nq <<< "$cell"; c="$ds-$n"; D="$DATA/$c"
  case $ds in sift128) dim=128;; dbpedia-openai3-1536) dim=1536;; dbpedia-openai3-768) dim=768;; dbpedia-openai3-256) dim=256;; *) echo "unknown dataset $ds" >&2; exit 2;; esac
  S1=$((dim / 16)); S2=$((dim / 8)); S3=$((dim / 4))
  heap=2g; jheap=2g; [ "$n" -ge 1000000 ] && { heap=4g; jheap=4g; }
  # 1536-d: the fp32 vectors alone are 0.6 GB at 100k and 6.1 GB at 999k (the harness holds them all on the heap, ArcadeDB caches them): heaps sized for that (an estimate: the first 1M step shows if it holds)
  if [ "$ds" = dbpedia-openai3-1536 ] || [ "$ds" = dbpedia-openai3-768 ]; then heap=4g; jheap=3g; [ "$n" -ge 1000000 ] && { heap=9g; jheap=9g; }; fi
  step "$c.prep" "PREP ok" py "$HERE/prep_data.py" "$ds" "$n" "$nq" "$DATA" || continue
  for arm in NONE INT8 BINARY PQ$S1 PQ$S2 PQ$S3; do
    want "$arm" || continue
    db="$WORK/$c/arcade-$arm"
    step "$c.arcade-$arm.build" "BUILD ok" env BENCH_HEAP=$heap "$(command -v uv)" run --project "$HERE" --frozen python "$HERE/arcade_arm.py" build "$arm" "$D" "$db" || continue
    if step "$c.arcade-$arm.query" "QUERY ok" env BENCH_HEAP=$heap "$(command -v uv)" run --project "$HERE" --frozen python "$HERE/arcade_arm.py" query "$arm" "$D" "$db"; then [ "$KEEP_DB" = 1 ] || rm -rf "$db"; fi
  done
  for spec in FP32:0 PQ:$S1 PQ:$S2 PQ:$S3 BQ:0 NVQ:$S3; do
    arm=${spec%%:*}; sub=${spec##*:}; nm=$arm; [ "$sub" != 0 ] && nm=$arm$sub; want "jv-$nm" || continue
    step "$c.jv-$nm" "JV ok" java "${JFLAGS[@]}" -Xmx$jheap -cp "$CLASSES:$JCPV" JvScreen --arm "$arm" --sub "$sub" --dir "$D" --work "$WORK/$c/jv" || true
    rm -rf "$WORK/$c/jv"
  done
done
echo "ALLDONE mode=$MODE out=$OUT"
