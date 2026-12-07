#!/usr/bin/env bash
# REMOVE WHEN: the tx-atomicity hunt of 2026-10-21 is read and any finding filed or dropped
# run_guard.sh <sha10> <jdk>  -> out-guard/<sha10>-<jdk>.txt   (docker, cores 2-5 only, nice 10)
set -u; D=$(cd "$(dirname "$0")" && pwd); S=$1; J=$2; mkdir -p "$D/out-guard"
docker run --rm --user "$(id -u):$(id -g)" -e HOME=/tmp -w /tmp --cpuset-cpus 2-5 -m 3g -v "$HOME/build-scratch/jars-$S/arcadedb-lib:/alib:ro" -v "$D:/work:ro" \
  eclipse-temurin:$J-jdk nice -n 10 java -Xmx2g -cp "/alib/*" /work/TxGuard.java /tmp/txg 2>&1 | grep -o -E '(engine [0-9].*|RESULT.*|Exception.*|.*error:.*)' > "$D/out-guard/$S-$J.txt"
cat "$D/out-guard/$S-$J.txt"
