#!/usr/bin/env bash
# run_ref.sh smoke|full: the LanceDB (lance-ref/) and Apache Lucene (lucene-ref/) REFERENCE arms of the quantization screen. Untimed, information only.
# Run it through quiet_build (never directly), see README "LanceDB and Lucene reference arms (2026-10-26)":
#   HEAVY_CPUS=8-11 NEED_GB=8 JOB_MEM_GB=10 setsid nohup bash ../../tools/quiet_build.sh bash $PWD/run_ref.sh full > ref-full.out 2>&1 < /dev/null &
# One process per arm (VmHWM is per arm). Resumable: an arm whose log ends with ARMDONE is skipped. ALLDONE.<mode> is written last.
set -u
MODE=${1:-smoke}; HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
SC=${SC:-$HOME/build-scratch/vector-quant-screen}; DATA=$SC/data; OUT=${OUT:-$HERE/out-ref}; WORK=$SC/ref-work
JAR=$(readlink -f "$SC")/lucene-ref/jars/lucene-core-10.5.2.jar; CLASSES=$(readlink -f "$SC")/lucene-ref/classes
export UV_PROJECT_ENVIRONMENT=$SC/venv-lance-ref
mkdir -p "$OUT" "$WORK" "$CLASSES"
if [ "$MODE" = smoke ]; then CELLS="sift128-10000:EUCLIDEAN:128"
else CELLS="sift128-100000:EUCLIDEAN:128 dbpedia-openai3-768-100000:COSINE:768 dbpedia-openai3-256-100000:COSINE:256 dbpedia-openai3-1536-100000:COSINE:1536"; fi
(cd "$HERE/lance-ref" && uv sync --frozen -q) || { echo "uv sync failed"; exit 1; }
[ -e "$CLASSES/LuceneScreen.class" ] || docker run --rm --user "$(id -u):$(id -g)" -v "$(readlink -f "$SC"):$(readlink -f "$SC")" -v "$HERE/lucene-ref:/src:ro" amazoncorretto:25 javac -nowarn -cp "$JAR" -d "$CLASSES" /src/LuceneScreen.java || exit 1
done_() { grep -q '^ARMDONE' "$1" 2>/dev/null; }
for spec in $CELLS; do
  IFS=: read -r cell sim dim <<< "$spec"; D=$DATA/$cell
  [ -e "$D/gt.npy" ] || { echo "SKIP $cell: not prepared"; continue; }
  heap=3g; [ "$dim" -ge 1536 ] && heap=5g
  arms="flat pq:$((dim / 16)) pq:$((dim / 8)) pq:$((dim / 4)) rq:1 rq:2 rq:4 rq:8 sq hnswsq hnswpq:$((dim / 8))"
  for arm in $arms; do
    log=$OUT/$cell.lance-${arm/:/}.log; done_ "$log" && continue
    echo "$(date +%T) lance $cell $arm"
    (cd "$HERE/lance-ref" && uv run --frozen python lance_arm.py --dir "$D" --dataset "$cell" --sim "$sim" --arm "$arm" --work "$WORK/$cell/lance-${arm/:/}") > "$log" 2>&1 || echo "arm failed: $log"
    rm -rf "$WORK/$cell/lance-${arm/:/}"
  done
  for arm in FP32 SQ8 SQ7 SQ4 BBQ1 BBQ2; do
    log=$OUT/$cell.lucene-$arm.log; done_ "$log" && continue
    echo "$(date +%T) lucene $cell $arm"
    java --add-modules jdk.incubator.vector --enable-native-access=ALL-UNNAMED -Xmx$heap -cp "$CLASSES:$JAR" LuceneScreen --arm "$arm" --dir "$D" --dataset "$cell" --sim "$sim" --work "$WORK" > "$log" 2>&1 || echo "arm failed: $log"
    rm -rf "$WORK/$cell/lucene-$arm"
  done
done
date +%FT%T > "$OUT/ALLDONE.$MODE"; echo "ALLDONE mode=$MODE"
