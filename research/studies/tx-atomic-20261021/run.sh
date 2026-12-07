#!/usr/bin/env bash
# REMOVE WHEN: the tx-atomicity hunt of 2026-10-21 is read and any finding filed or dropped
# run.sh <sha10> <jdk> [cases.jsonl]  -> out/<sha10>-<jdk>.jsonl   (docker, cores 12-13; NOT on the benchmark cores 6-7)
set -u; D=$(cd "$(dirname "$0")" && pwd); S=$1; J=$2; C=${3:-cases.jsonl}; mkdir -p "$D/out"
[ -f "$D/$C" ] || python3 "$D/gen_tx.py" "$D/$C"
docker run --rm --user "$(id -u):$(id -g)" -e HOME=/tmp -w /tmp --cpuset-cpus 12-13 -m 3g -v "$HOME/build-scratch/jars-$S/arcadedb-lib:/alib:ro" -v "$D:/work:ro" -v "$D/out:/out" \
  eclipse-temurin:$J-jdk nice -n 19 java -Xmx2g -cp "/alib/*" /work/TxAtomic.java /tmp/txa "/work/$C" "/out/$S-$J.jsonl" > "$D/out/$S-$J.log" 2>&1
python3 "$D/classify.py" "$D/out/$S-$J.jsonl"
