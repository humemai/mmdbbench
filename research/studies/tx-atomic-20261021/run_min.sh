#!/usr/bin/env bash
# REMOVE WHEN: the tx-atomicity hunt of 2026-10-21 is read and any finding filed or dropped
# run_min.sh <sha10> <jdk>  -> out-min/<sha10>-<jdk>.jsonl   (docker, cores 2-5 only, nice 10)
set -u; D=$(cd "$(dirname "$0")" && pwd); S=$1; J=$2; mkdir -p "$D/out-min"
docker run --rm --user "$(id -u):$(id -g)" -e HOME=/tmp -w /tmp --cpuset-cpus 2-5 -m 3g -v "$HOME/build-scratch/jars-$S/arcadedb-lib:/alib:ro" -v "$D:/work:ro" -v "$D/out-min:/out" \
  eclipse-temurin:$J-jdk nice -n 10 java -Xmx2g -cp "/alib/*" /work/TxAtomic.java /tmp/txa /work/min_cases.jsonl "/out/$S-$J.jsonl" > "$D/out-min/$S-$J.log" 2>&1
python3 "$D/classify.py" "$D/out-min/$S-$J.jsonl" 0 | head -14
