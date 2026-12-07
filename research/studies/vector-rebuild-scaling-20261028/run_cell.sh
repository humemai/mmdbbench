#!/usr/bin/env bash
# run_cell.sh N QUANT PAR REP: one RebuildScaling run in one docker container (JDK 25), engine jars JARS (default: main 33e4747899).
# Env: CPUS (default 8-13) HEAP (default 6g) MEM (default 8g) JARS OUT (log dir, default ./results) DATA_BASE/DATA_Q override. Log: $OUT/n<N>-<QUANT>-p<PAR>-r<REP>.log ; exit = the probe's exit (1 = no rebuild seen).
# Data: N <= 100000 uses the 100k sift128 prep (base.npy, q.npy); N > 100000 uses sift_train.npy (1M x 128) and the first 100 rows of sift_test.npy.
set -u
N=$1; Q=$2; PAR=$3; REP=$4; H=$(cd "$(dirname "$0")" && pwd)
J=${JARS:-$BUILD_SCRATCH/jars-33e4747899/arcadedb-lib}; CPUS=${CPUS:-8-13}; HEAP=${HEAP:-6g}; MEM=${MEM:-8g}; OUT=${OUT:-$H/results}; mkdir -p "$OUT"
if [ "$N" -le 100000 ]; then D=$BUILD_SCRATCH/vector-quant-screen/data/sift128-100000; B=base.npy; QQ=q.npy; else D=~/bench-data/dense1m; B=sift_train.npy; QQ=sift_test.npy; fi
LOG=$OUT/n$N-$Q-p$PAR-r$REP.log
echo "$(date -Is) start n=$N quant=$Q par=$PAR rep=$REP cpus=$CPUS heap=$HEAP mem=$MEM jars=$J" > "$LOG"
docker run --rm --cpuset-cpus "$CPUS" -m "$MEM" -e ENGINE_NOTE="$(cat "$J/../BUILD-INFO.txt" 2>/dev/null | head -1 | tr -d '\n')" -v "$J:/jars:ro" -v "$D:/data:ro" -v "$H:/w:ro" -w /tmp eclipse-temurin:25-jdk bash -c \
  "mkdir -p /tmp/c && javac -cp '/jars/*' -d /tmp/c /w/RebuildScaling.java && java -Xmx$HEAP -cp '/jars/*:/tmp/c' RebuildScaling /tmp/db /data/$B /data/$QQ $N $Q $PAR n$N-$Q-p$PAR-r$REP" >> "$LOG" 2>&1; rc=$?
echo "$(date -Is) end rc=$rc" >> "$LOG"
tr '\r' '\n' < "$LOG" | grep -E '^(CHECK|RESULT)' | cut -c1-400; exit $rc
