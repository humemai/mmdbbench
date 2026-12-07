#!/usr/bin/env bash
# build-int8-layer.sh: compile this folder's layer (src/main/java/vq, a copy of ../java-layer's with two info labels fixed) against the re-pinned #709 jar (target/), write MANIFEST-int8-r934c13.txt, then a PLUMBING smoke of the
# two arms (jv-FP32, jv-INT8) on the 10k cells: private scratch dirs (int8-plumbing-r934c13, NOT the first run's int8-plumbing), 200 queries, recall lines only (no seconds are read from it, nothing of it is a result).
# Called at the end of build-jvector-int8.sh, inside the same MEASURE-QUEUE job. Copy of ../java-layer/build-int8-layer.sh. REMOVE WHEN: the re-run is decided in ../../../DECISIONS.md.
set -euo pipefail; . "$(dirname "$0")/env.sh"
[ -f "${INT8_JAR:-}" ] || { echo "no #709 jar: run build-jvector-int8.sh first" >&2; exit 4; }
cd "$JL"
mvnx() { JAVA_HOME=$BUILD_JDK "$MVN" -q -B "$@" -Dwheel.jars="$WHEEL_JARS" -Dint8.jar="$INT8_JAR" package; }
mvnx -o || mvnx
[ -e "$JL/target/classes/vq/JvInt8Arm.class" ] || { echo "JvInt8Arm not compiled" >&2; exit 5; }
[ -e "$JL/target/classes/vq/Layer1Main.class" ] || { echo "Layer1Main not compiled" >&2; exit 5; }
{ echo "# jv-int8-r934c13 MANIFEST: what the re-run's jvector INT8 numbers were built and run against (jvector PR #709 head 934c13a151, no patch)"
  echo "built $(date -u +%FT%TZ) on $(uname -r)"; echo "classes: $JL/target/classes (this folder's pom.xml)"
  echo "jvector int8 jar (sha256): $INT8_JAR"; sha256sum "$INT8_JAR"; echo "build record:"; cat "$JL/JVECTOR-INT8-JARS-r934c13.txt"
  echo "wheel jars dir (every jar here except jvector-4.0.1.jar is on the classpath): $WHEEL_JARS"
  ( cd "$WHEEL_JARS" && sha256sum arcadedb-engine-*.jar agrona-*.jar lz4-java-*.jar slf4j-api-*.jar )
  echo "run JDK: $(java -version 2>&1 | head -1)"; echo "build JDK: $("$BUILD_JDK/bin/javac" -version 2>&1)"
} > "$JL/MANIFEST-int8-r934c13.txt"
cat "$JL/MANIFEST-int8-r934c13.txt"
SM=$SCR/int8-plumbing-r934c13; rm -rf "$SM"; mkdir -p "$SM"
for cell in sift128-10000 dbpedia-openai3-1536-10000; do
  L1OUT=$SM/out L1WORK=$SM/work NQ=200 HEAP=2g bash "$JL/run_ab_java.sh" prep "$cell"
  for arm in jv-FP32 jv-INT8; do
    f=$SM/out/$cell/$arm.query.log; [ -e "$SM/out/$cell/$arm.done" ] && grep -q '"phase":"calib"' "$f" && ! grep -q '^SKIP' "$f" || { echo "PLUMBING FAILED $cell $arm" >&2; exit 6; }
    echo "plumbing $cell $arm: $(grep -h '"phase":"calib"' "$f" | tail -1)"
  done
  grep -h '^INFO layer1' "$SM/out/$cell/jv-INT8.query.log" | head -1
done
echo "LAYER-SMOKE ok"
