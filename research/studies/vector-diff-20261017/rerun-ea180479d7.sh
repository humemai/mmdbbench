#!/usr/bin/env bash
# Copy of run.sh + matrix.sh + edgeall.sh for main ea180479d7: jars-ea180479d7, cores 14-15 (was 6-7), outputs out-ea180479d7/ (same tag names m25/m21/edge-m25-SIM as the baseline in out/).
# full matrix on JDK 25 (m25), short matrix on JDK 21 (m21), edge-only runs on both; then summarize.py -> out-ea180479d7/summary-body.txt
L=$HOME/build-scratch/jars-ea180479d7/arcadedb-lib; D=$(cd "$(dirname "$0")" && pwd); OUT=$D/out-ea180479d7; mkdir -p "$OUT"
run1() { local JDK=$1 NAME=$2; shift 2
  local T; T=$(mktemp -d ~/build-scratch/vfd-XXXXXX); mkdir -p "$T/disk"; cp "$D/VectorDiff.java" "$T/"
  local CN="vfd-$NAME-$$"; local EXTRA=""; [ "$JDK" = 25 ] && EXTRA="-XX:+UseCompactObjectHeaders"
  docker run --rm --name "$CN" --user "$(id -u):$(id -g)" --cpuset-cpus 14-15 -m 4g -e HOME=/w -v "$T:/w" -v "$L:/alib:ro" -w /w eclipse-temurin:$JDK-jdk \
    java -Xmx2g $EXTRA --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp '/alib/*' VectorDiff.java /w/disk/db "$@" > "$OUT/$NAME.txt" 2> "$OUT/$NAME.err"
  echo "exit $?" >> "$OUT/$NAME.txt"; rm -rf "${T:?}"; }
matrix() { local JDK=$1 TAG=$2 SHORT=${3:-}
  for SIM in COSINE EUCLIDEAN DOT_PRODUCT; do
    run1 $JDK "$TAG-$SIM-d8-n2000" "$SIM" 8 2000 11 1
    [ -z "$SHORT" ] && run1 $JDK "$TAG-$SIM-d32-n10000-b4-graphvec" "$SIM" 32 10000 12 4 ', "storeVectorsInGraph": true'
    run1 $JDK "$TAG-$SIM-d64-n20000-vertex" "$SIM" 64 20000 13 1 '' vertex
  done; echo "matrix $TAG done $(date +%T)"; }
matrix 25 m25; matrix 21 m21 short
for cfg in "25 m25" "21 m21"; do set -- $cfg; for SIM in COSINE EUCLIDEAN DOT_PRODUCT; do run1 $1 "edge-$2-$SIM" "$SIM" 8 0 1; done; done
python3 -I "$D/summarize.py" "$OUT" > "$OUT/summary-body.txt" 2>&1
grep -H "^EDGE BAD" "$OUT"/edge-*.txt > "$OUT/edge-bad.txt" 2>/dev/null; echo "vector done"
