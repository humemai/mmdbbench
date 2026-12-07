#!/usr/bin/env bash
# run.sh JARS_DIR [N] [DIM] [NQ]: Mem73 for QUANT in NONE INT8 x MODE in api sql, one fresh JVM per step, JDK 25 (docker, cores 4,5, 4 GB, -Xmx3g). Untimed. Log: run.log
set -u
J=$1; N=${2:-50000}; DIM=${3:-768}; NQ=${4:-2000}; H=$(cd "$(dirname "$0")" && pwd)
docker run --rm --cpuset-cpus 4,5 -m 4g -v "$J:/jars:ro" -v "$H:/w" -w /w eclipse-temurin:25-jdk bash -c "
  set -e; mkdir -p /tmp/c; javac -cp '/jars/*' -d /tmp/c Mem73.java
  for qt in NONE INT8; do
    java -Xmx3g -cp '/jars/*:/tmp/c' Mem73 build /tmp/db-\$qt $N $DIM \$qt
    for m in api sql; do echo \"== \$qt \$m\"; java -Xmx3g -cp '/jars/*:/tmp/c' Mem73 query /tmp/db-\$qt \$m $NQ $DIM; done
  done" > "$H/run.log" 2>&1; rc=$?
grep -E '^(==|RESULT)' "$H/run.log"; exit $rc
