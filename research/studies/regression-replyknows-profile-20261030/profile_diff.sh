#!/usr/bin/env bash
# profile_diff.sh [A_LIB B_LIB]: JFR profile diff of the plain-Cypher `replyknows` query (4 hops, no view) of the gavlsqbshape set, ArcadeDB 26.10.2 (A, e5040d0339)
# against main 888b83c926 (B). Start it only through MEASURE-QUEUE.txt (MEASURE 1).
# Program: GavReplyKnowsLoop.java (same schema, seeded data and query as gav-lsqb-shape-20261009/GavLsqbShape.java; load() copied unchanged; it builds its own database
# under $WORK inside the run, there is no prepared database to reuse). Per run: one fresh container (eclipse-temurin:25-jdk, -m $MEM, cores $CPUS), javac against the
# library, then one fresh JVM with the sweep's flags (-Xmx$XMX -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED).
# Three kinds of runs, chosen by env (the first is the default):
#   JFR mode (neither NOJFR nor SWEEP_SHAPE): JFR `settings=profile`, `stackdepth=64`; load, WARM_S s warm-up loop, DUR_S s timed loop (only that loop is counted); the
#     reduction (jfr_all.awk) runs in the container, the diff (jfr_diff.awk) on the host. ROUNDS=2 gives A B B A, the recordings of an arm are pooled.
#   NOJFR=1 (timing only, windows): no recording, no warm-up excluded: the loop runs DUR_S s from the first query and prints per window of WIN_S s the query count and the
#     mean ms per query. WIN_ROUNDS runs per arm (ABBA order, default 3).
#   SWEEP_SHAPE=1 (timing only, the sweep's exact shape): GavLsqbShape's no-view timing (baseline count, warm-up count, median of 7 timed runs, queries knows2,
#     tagcreator, replyknows in that order), one fresh JVM per run, SWEEP_ROUNDS runs per arm (ABBA order, default 6).
#   NOJFR=1 and SWEEP_SHAPE=1 together run both blocks (sweep shape first). Then timing_summary.py prints the window means side by side (B/A per window) and the
#   sweep-shape medians B/A to $OUT/TIMING.txt.
# Exit 1 when a container step fails, an expected output line is missing, a recording holds fewer than MINLOOP timed-loop samples, or the summary/diff fails. Exit 2 on a bad argument.
# Env (defaults): CPUS=14,15 MEM=3g XMX=2g IMAGE=eclipse-temurin:25-jdk WARM_S=20 DUR_S=60 ROUNDS=2 MINLOOP=1000 TOPN=40 WIN_S=2 WIN_ROUNDS=3 SWEEP_ROUNDS=6
#   WORK=$HOME/build-scratch/regression-replyknows-profile/work OUT=$H/out DIFF_ONLY=1 (skip the runs, only rebuild the table or summary from $OUT)
# A_LIB / B_LIB default to $HOME/build-scratch/jars-e5040d0339/arcadedb-lib and jars-888b83c926/arcadedb-lib.
set -u
H=$(cd "$(dirname "$0")" && pwd)
A_LIB=${1:-$HOME/build-scratch/jars-e5040d0339/arcadedb-lib}; B_LIB=${2:-$HOME/build-scratch/jars-888b83c926/arcadedb-lib}
CPUS=${CPUS:-14,15}; MEM=${MEM:-3g}; XMX=${XMX:-2g}; IMAGE=${IMAGE:-eclipse-temurin:25-jdk}; WARM_S=${WARM_S:-20}; DUR_S=${DUR_S:-60}; ROUNDS=${ROUNDS:-2}
MINLOOP=${MINLOOP:-1000}; TOPN=${TOPN:-40}; WORK=${WORK:-$HOME/build-scratch/regression-replyknows-profile/work}; OUT=${OUT:-$H/out}; DIFF_ONLY=${DIFF_ONLY:-0}
NOJFR=${NOJFR:-0}; SWEEP_SHAPE=${SWEEP_SHAPE:-0}; WIN_S=${WIN_S:-2}; WIN_ROUNDS=${WIN_ROUNDS:-3}; SWEEP_ROUNDS=${SWEEP_ROUNDS:-6}
SUSP='ResettableIteratorBase|EdgeIterator|IteratorFilter|EdgeEntry|VertexIterator|RIDIterator|TransactionContext|getWrittenRecord|getTransactionIfExists|takeValidatedRecord|lastEntryAt|walkable|getPinnedPage|PageId'
for L in "$A_LIB" "$B_LIB"; do
  ls "$L"/arcadedb-engine-*.jar > /dev/null 2>&1 || { echo "profile_diff: no arcadedb-engine jar in $L" >&2; exit 2; }
  ls "$L" | grep -qi 'ha-raft' && { echo "profile_diff: refusing, ha-raft jar in $L" >&2; exit 2; }
done
mkdir -p "$OUT" "$WORK" || exit 2
read -r -d '' INNER <<'INNER_EOF'
set -euo pipefail
mkdir -p /tmp/c
javac -nowarn -cp '/alib/*' -d /tmp/c /w/GavReplyKnowsLoop.java
FLAGS="-XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED"
ORD=""; [ -n "${SWEEP_ORDER:-}" ] && ORD="-Dsweep.order=$SWEEP_ORDER"
echo "INFO mode=$MODE image=$(java -version 2>&1 | head -1) flags=-Xmx$XMX $FLAGS $ORD cpus=$(nproc) engine=$STAMP"
if [ "$MODE" = jfr ]; then
  java -Xmx"$XMX" $FLAGS -XX:FlightRecorderOptions=stackdepth=64 -XX:StartFlightRecording=settings=profile,filename=/out/$TAG.jfr,dumponexit=true \
    -cp '/alib/*:/tmp/c' GavReplyKnowsLoop /work/db-$TAG "$WARM_S" "$DUR_S" jfr
  [ -s /out/$TAG.jfr ] || { echo "no recording /out/$TAG.jfr"; exit 7; }
  jfr print --events jdk.ExecutionSample --stack-depth 64 /out/$TAG.jfr | awk -f /w/jfr_all.awk > /out/$TAG.tsv
else
  java -Xmx"$XMX" $FLAGS $ORD -cp '/alib/*:/tmp/c' GavReplyKnowsLoop /work/db-$TAG "$WARM_S" "$DUR_S" "$MODE" "$WIN_S"
fi
INNER_EOF
# run_one MODE(jfr|windows|sweep) TAG ARM(A|B)
run_one() {
  local mode=$1 tag=$2 arm=$3 lib ej stamp
  if [ "$arm" = A ]; then lib=$A_LIB; else lib=$B_LIB; fi
  ej=$(ls "$lib"/arcadedb-engine-*.jar | grep -vE 'sources|tests' | head -1)
  stamp=$(unzip -p "$ej" com/arcadedb/arcadedb.properties | grep -E '^(version|buildNumber)' | tr '\n' ' ')
  echo "== $tag ($mode): $lib ($IMAGE, cores $CPUS, -m $MEM, -Xmx$XMX)"
  docker run --rm --cpuset-cpus "$CPUS" -m "$MEM" --memory-swap "$MEM" --user "$(id -u):$(id -g)" -e HOME=/tmp \
    -e STAMP="$stamp" -e TAG="$tag" -e MODE="$mode" -e XMX="$XMX" -e WARM_S="$WARM_S" -e DUR_S="$DUR_S" -e WIN_S="$WIN_S" -e SWEEP_ORDER="${SWEEP_ORDER:-}" \
    -v "$lib:/alib:ro" -v "$H:/w:ro" -v "$WORK:/work" -v "$OUT:/out" -w /tmp "$IMAGE" bash -c "$INNER" > "$OUT/$tag.log" 2>&1 \
    || { echo "$tag: container step failed, tail of $OUT/$tag.log:"; tail -n 15 "$OUT/$tag.log"; return 1; }
  grep -E '^(INFO|RESULT|TIMED_END|FIRST_MS|SWEEP)' "$OUT/$tag.log"
  case $mode in
    jfr) grep -q '^TIMED_END queries=' "$OUT/$tag.log" || { echo "$tag: no TIMED_END line in $OUT/$tag.log"; return 1; } ;;
    windows) grep -q '^WIN idx=' "$OUT/$tag.log" || { echo "$tag: no WIN line in $OUT/$tag.log"; return 1; } ;;
    sweep) [ "$(grep -c '^SWEEP name=' "$OUT/$tag.log")" = 3 ] || { echo "$tag: not three SWEEP lines in $OUT/$tag.log"; return 1; } ;;
  esac
  return 0
}
# order R: arm order of round R, ABBA (odd rounds A then B, even rounds B then A)
order() { if [ $(($1 % 2)) = 1 ]; then echo "A B"; else echo "B A"; fi; }
rc=0
if [ "$NOJFR" = 1 ] || [ "$SWEEP_SHAPE" = 1 ]; then
  if [ "$DIFF_ONLY" != 1 ]; then
    rm -f "$OUT"/win-*.log "$OUT"/sweep-*.log "$OUT"/TIMING.txt || exit 2
    if [ "$SWEEP_SHAPE" = 1 ]; then
      for r in $(seq 1 "$SWEEP_ROUNDS"); do for arm in $(order "$r"); do run_one sweep "sweep-$arm.$r" "$arm" || rc=1; done; done
    fi
    if [ "$NOJFR" = 1 ]; then
      for r in $(seq 1 "$WIN_ROUNDS"); do for arm in $(order "$r"); do run_one windows "win-$arm.$r" "$arm" || rc=1; done; done
    fi
    [ "$rc" = 0 ] || { echo "profile_diff: a run failed, no summary"; exit 1; }
  fi
  python3 -I "$H/timing_summary.py" "$OUT" | tee "$OUT/TIMING.txt"
  exit "${PIPESTATUS[0]}"
fi
if [ "$DIFF_ONLY" != 1 ]; then
  rm -f "$OUT"/[AB].*.tsv "$OUT"/[AB].*.log "$OUT"/[AB].*.jfr || exit 2
  n=0
  for arm in $(for r in $(seq 1 "$ROUNDS"); do order "$r"; done); do
    n=$((n + 1)); run_one jfr "$arm.$n" "$arm" || rc=1
  done
  [ "$rc" = 0 ] || { echo "profile_diff: a run failed, no diff"; exit 1; }
fi
# ---- reduce: one stream for jfr_diff.awk
ls "$OUT"/A.*.tsv > /dev/null 2>&1 && ls "$OUT"/B.*.tsv > /dev/null 2>&1 || { echo "profile_diff: no reduced recordings for both arms in $OUT" >&2; exit 1; }
STREAM=$(mktemp "${TMPDIR:-/tmp}/pd-stream.XXXXXX") || exit 1
trap 'rm -f "$STREAM"' EXIT
for f in "$OUT"/[AB].*.tsv; do
  b=$(basename "$f" .tsv); arm=${b%%.*}; log=$OUT/$b.log
  loop=$(sed -n 's/^#META.*loop=\([0-9]*\).*/\1/p' "$f")
  [ -n "$loop" ] && [ "$loop" -ge "$MINLOOP" ] || { echo "profile_diff: $b has ${loop:-no} timed-loop samples (< $MINLOOP): no timed samples" >&2; exit 1; }
  te=$(grep -E '^TIMED_END queries=' "$log") || { echo "profile_diff: no TIMED_END in $log" >&2; exit 1; }
  qn=$(printf '%s' "$te" | sed -n 's/.*queries=\([0-9]*\).*/\1/p'); mm=$(printf '%s' "$te" | sed -n 's/.*mean_ms=\([0-9.]*\).*/\1/p')
  [ -n "$qn" ] && [ -n "$mm" ] || { echo "profile_diff: cannot parse TIMED_END of $b" >&2; exit 1; }
  printf 'RUN\t%s\t%s\t%s\n' "$arm" "$qn" "$mm" >> "$STREAM"
  printf 'META\t%s\t%s\n' "$arm" "$loop" >> "$STREAM"
  grep -v '^#META' "$f" | awk -F'\t' -v arm="$arm" 'NF == 3 { printf "F\t%s\t%s\t%s\t%s\n", arm, $1, $2, $3 }' >> "$STREAM"
  echo "recording $b: queries $qn, mean $mm ms, timed-loop samples $loop ($(sed -n 's/^#META.*truncated=\([0-9]*\)/\1/p' "$f") cut at the depth limit)"
done
awk -v TOPN="$TOPN" -v SUSP="$SUSP" -f "$H/jfr_diff.awk" "$STREAM" | tee "$OUT/DIFF.txt"
exit "${PIPESTATUS[0]}"
