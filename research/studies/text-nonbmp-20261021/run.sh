#!/usr/bin/env bash
# REMOVE WHEN: see TextNonBmp.java. run.sh <sha10> <jdk> -> out/<sha10>-<jdk>.txt (cases.json from ref.py gen)
set -u; D=$(cd "$(dirname "$0")" && pwd); S=$1; J=$2; mkdir -p "$D/out"
nice -n 10 docker run --rm --user "$(id -u):$(id -g)" -e HOME=/tmp -w /tmp --cpuset-cpus 8-11 -m 3g -v "$HOME/build-scratch/jars-$S/arcadedb-lib:/alib:ro" -v "$D:/work:ro" \
  eclipse-temurin:$J-jdk java -Xmx2g -cp "/alib/*" /work/TextNonBmp.java /tmp/tnb /work/${CASES:-cases.json} $S 2>&1 | grep -o 'RESULT.*' > "$D/out/$S-$J.txt"; head -c 600 "$D/out/$S-$J.txt"; wc -l "$D/out/$S-$J.txt"
