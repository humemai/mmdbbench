#!/usr/bin/env bash
# run_cell_jdk.sh N QUANT PAR REP: run_cell.sh with the JDK and the probe as env vars (run_cell.sh is JDK 25 and RebuildScaling only; this is a NEW copy, run_cell.sh is untouched).
# Env: JDK (default 25: image eclipse-temurin:$JDK-jdk) PROBE (default RebuildScaling10904: the class in $PROBE.java next to this script) JAVA_FLAGS (default "--add-modules jdk.incubator.vector", as the stale-index and record-bytes probes)
#      CPUS (default 8-13) HEAP (default 6g) MEM (default 8g) JARS (REQUIRED here, no default pin) OUT (log dir, default ./results). Log: $OUT/n<N>-<QUANT>-p<PAR>-r<REP>.log ; exit = the probe's exit (1 = no rebuild seen).
# QUANT is the engine's quantization name (NONE or PRODUCT; PRODUCT = pqSubspaces 16, pqClusters 256). Data as run_cell.sh: N <= 100000 uses the 100k sift128 prep.
set -u
N=$1; Q=$2; PAR=$3; REP=$4; H=$(cd "$(dirname "$0")" && pwd)
J=${JARS:?JARS=<dir with the engine jars> is required}; K=${JDK:-25}; PROBE=${PROBE:-RebuildScaling10904}; JF=${JAVA_FLAGS---add-modules jdk.incubator.vector}
CPUS=${CPUS:-8-13}; HEAP=${HEAP:-6g}; MEM=${MEM:-8g}; OUT=${OUT:-$H/results}; mkdir -p "$OUT"
[ -f "$H/$PROBE.java" ] || { echo "no probe $H/$PROBE.java"; exit 2; }
if [ "$N" -le 100000 ]; then D=$BUILD_SCRATCH/vector-quant-screen/data/sift128-100000; B=base.npy; QQ=q.npy; else D=~/bench-data/dense1m; B=sift_train.npy; QQ=sift_test.npy; fi
LOG=$OUT/n$N-$Q-p$PAR-r$REP.log
echo "$(date -Is) start n=$N quant=$Q par=$PAR rep=$REP jdk=$K probe=$PROBE cpus=$CPUS heap=$HEAP mem=$MEM jars=$J" > "$LOG"
docker run --rm --cpuset-cpus "$CPUS" -m "$MEM" -e ENGINE_NOTE="$(cat "$J/../BUILD-INFO.txt" 2>/dev/null | head -1 | tr -d '\n')" -v "$J:/jars:ro" -v "$D:/data:ro" -v "$H:/w:ro" -w /tmp "eclipse-temurin:${K}-jdk" bash -c \
  "mkdir -p /tmp/c && javac -cp '/jars/*' -d /tmp/c /w/$PROBE.java && java -Xmx$HEAP $JF -cp '/jars/*:/tmp/c' $PROBE /tmp/db /data/$B /data/$QQ $N $Q $PAR n$N-$Q-p$PAR-r$REP" >> "$LOG" 2>&1; rc=$?
echo "$(date -Is) end rc=$rc" >> "$LOG"
tr '\r' '\n' < "$LOG" | grep -E '^(CHECK|RESULT)' | cut -c1-600; exit $rc
