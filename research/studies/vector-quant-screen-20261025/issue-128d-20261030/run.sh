#!/usr/bin/env bash
# run.sh JARS_DIR: compile Repro128d against the ArcadeDB jars in JARS_DIR (the `lib/` directory of a distribution; mounted read-only) and run it in an eclipse-temurin container,
# one container per dimension (default 128 then 1536): `build` (generate N vectors, CREATE INDEX ... LSM_VECTOR ... "quantization": "NONE", graph build), then `query` in a fresh JVM
# (database reopened, warm-up, Q timed queries). Output per dimension: $OUT/dim<D>.log with the RESULT line, and with JFR=1 a JFR recording of the whole query JVM plus
# $OUT/dim<D>-top.txt: `jfr print --events jdk.ExecutionSample --stack-depth 64` reduced by jfr_top.awk to the samples whose stack holds Repro128d.timedLoop (the timed loop only).
# Exit 1 when a container step fails or a RESULT line is missing; with JFR=1 also when no timed sample is found.
# Environment (defaults): DIMS="128 1536" N=100000 QUERIES=30000 WARM=10000 EF=50 JFR=0 COMPACT=0 (1 = -XX:+UseCompactObjectHeaders; default headers match the issue)
#   IMAGE=eclipse-temurin:25-jdk CPUS=14,15 MEM_GB=7 BUILD_HEAP=4g QUERY_HEAP=3g WORK=$H/work (databases, about 0.75 GB at 1536 dimensions) OUT=$H/out
#   EXTRA="--base F.fvecs --queries-file Q.fvecs" (passed to both steps; use with DIMS of the file's dimension; the container then needs the files mounted: put them under WORK)
# Example: JFR=1 WORK=$HOME/build-scratch/repro128d bash run.sh /path/to/lib
set -u
JARS=${1:?usage: run.sh JARS_DIR}
H=$(cd "$(dirname "$0")" && pwd)
WORK=${WORK:-$H/work}; OUT=${OUT:-$H/out}; IMAGE=${IMAGE:-eclipse-temurin:25-jdk}; CPUS=${CPUS:-14,15}; MEM_GB=${MEM_GB:-7}
DIMS=${DIMS:-"128 1536"}; N=${N:-100000}; QUERIES=${QUERIES:-30000}; WARM=${WARM:-10000}; EF=${EF:-50}; JFR=${JFR:-0}; COMPACT=${COMPACT:-0}
BUILD_HEAP=${BUILD_HEAP:-4g}; QUERY_HEAP=${QUERY_HEAP:-3g}; EXTRA=${EXTRA:-}
[ -d "$JARS" ] && ls "$JARS"/arcadedb-engine-*.jar > /dev/null 2>&1 || { echo "run.sh: no arcadedb-engine jar in $JARS" >&2; exit 2; }
mkdir -p "$WORK" "$OUT" || exit 2
read -r -d '' INNER <<'EOF'
set -euo pipefail
mkdir -p /tmp/c
javac -cp '/jars/*' -d /tmp/c /w/Repro128d.java
FLAGS="--add-modules jdk.incubator.vector --enable-native-access=ALL-UNNAMED"
[ "$COMPACT" = 1 ] && FLAGS="$FLAGS -XX:+UseCompactObjectHeaders"
echo "INFO run image=$(java -version 2>&1 | head -1) compact_headers=$COMPACT dim=$DIM cpus=$(nproc)"
java -Xmx"$BUILD_HEAP" $FLAGS -cp '/jars/*:/tmp/c' Repro128d build /work/db$DIM --dim "$DIM" --n "$N" $EXTRA
JFRF=""
[ "$JFR" = 1 ] && JFRF="-XX:FlightRecorderOptions=stackdepth=64 -XX:StartFlightRecording=settings=profile,filename=/out/dim$DIM.jfr,dumponexit=true"
java -Xmx"$QUERY_HEAP" $FLAGS $JFRF -cp '/jars/*:/tmp/c' Repro128d query /work/db$DIM --dim "$DIM" --queries "$QUERIES" --warm "$WARM" --ef "$EF" $EXTRA
if [ "$JFR" = 1 ]; then
  [ -s /out/dim$DIM.jfr ] || { echo "no recording /out/dim$DIM.jfr"; exit 7; }
  jfr print --events jdk.ExecutionSample --stack-depth 64 /out/dim$DIM.jfr | awk -f /w/jfr_top.awk > /out/dim$DIM-top.txt
  echo "---- JFR, timed loop only (dim $DIM) ----"; cat /out/dim$DIM-top.txt
fi
EOF
rc=0
for D in $DIMS; do
  echo "== dim $D: container $IMAGE cpus $CPUS mem ${MEM_GB}g"
  docker run --rm --cpuset-cpus "$CPUS" -m "${MEM_GB}g" --memory-swap "${MEM_GB}g" --user "$(id -u):$(id -g)" -e HOME=/tmp \
    -e DIM="$D" -e N="$N" -e QUERIES="$QUERIES" -e WARM="$WARM" -e EF="$EF" -e JFR="$JFR" -e COMPACT="$COMPACT" -e BUILD_HEAP="$BUILD_HEAP" -e QUERY_HEAP="$QUERY_HEAP" -e EXTRA="$EXTRA" \
    -v "$JARS:/jars:ro" -v "$H:/w:ro" -v "$WORK:/work" -v "$OUT:/out" -w /tmp "$IMAGE" bash -c "$INNER" > "$OUT/dim$D.log" 2>&1 \
    || { echo "dim $D: container step failed"; tail -n 20 "$OUT/dim$D.log"; rc=1; continue; }
  grep -E '^(INFO|BUILD|RESULT|RECALL)' "$OUT/dim$D.log"
  grep -q "^RESULT dim=$D n=$N queries=$QUERIES " "$OUT/dim$D.log" || { echo "dim $D: no RESULT line for n=$N queries=$QUERIES in $OUT/dim$D.log"; rc=1; }
  if [ "$JFR" = 1 ]; then
    grep -q '^(a) top 15' "$OUT/dim$D-top.txt" 2> /dev/null || { echo "dim $D: no timed JFR samples in $OUT/dim$D-top.txt"; rc=1; }
    cat "$OUT/dim$D-top.txt" 2> /dev/null
  fi
done
echo "---- summary ----"; cat "$OUT"/dim*.log 2> /dev/null | grep '^RESULT' || { echo "run.sh: no RESULT line at all"; rc=1; }
exit $rc
