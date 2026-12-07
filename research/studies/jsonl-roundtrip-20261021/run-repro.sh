#!/usr/bin/env bash
# REMOVE WHEN: the JSONL round-trip issue drafted from this folder is filed or dropped.
# run-repro.sh <sha10> <jdk> <Repro.java> -> out-repro/<Repro>-<sha10>-<jdk>.txt  (docker, cores 2-5, nice)
set -u; D=$(cd "$(dirname "$0")" && pwd); S=$1; J=$2; F=$3; mkdir -p "$D/out-repro"
nice -n 10 docker run --rm --user "$(id -u):$(id -g)" -e HOME=/tmp -w /tmp --cpuset-cpus 2-5 -m 3g -v "$HOME/build-scratch/jars-$S/arcadedb-lib:/alib:ro" -v "$D:/work:ro" \
  eclipse-temurin:$J-jdk java -Xmx2g --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp "/alib/*" /work/$F /tmp/rp 2>&1 \
  | grep -a '^RESULT\|error:\|^/work' > "$D/out-repro/${F%.java}-$S-$J.txt"; cat "$D/out-repro/${F%.java}-$S-$J.txt"
