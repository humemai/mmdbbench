#!/usr/bin/env bash
# REMOVE WHEN: see ListEq.java. run-byitem.sh <sha10> <jdk> -> out-byitem/<sha10>-<jdk>.txt (ByItemEq.java)
set -u; D=$(cd "$(dirname "$0")" && pwd); S=$1; J=$2; mkdir -p "$D/out-byitem"
docker run --rm --user "$(id -u):$(id -g)" -e HOME=/tmp -w /tmp --cpuset-cpus ${ARC_CPUS:-8-9} -m 3g -v "$HOME/build-scratch/jars-$S/arcadedb-lib:/alib:ro" -v "$D:/work:ro" \
  eclipse-temurin:$J-jdk java -Xmx2g -cp "/alib/*" /work/ByItemEq.java /tmp/bi 2>&1 | grep -o 'RESULT.*' > "$D/out-byitem/$S-$J.txt"; cat "$D/out-byitem/$S-$J.txt"
