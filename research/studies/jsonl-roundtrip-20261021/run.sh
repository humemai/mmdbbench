#!/usr/bin/env bash
# REMOVE WHEN: see RoundTrip.java. run.sh <sha10> <jdk> [arms] -> out/<sha10>-<jdk>.txt (arms default full,json,iso)
set -u; D=$(cd "$(dirname "$0")" && pwd); S=$1; J=$2; ARMS=${3:-full,json,iso}; mkdir -p "$D/out"
docker run --rm --user "$(id -u):$(id -g)" -e HOME=/tmp -w /tmp --cpuset-cpus 12-13 -m 3g -v "$HOME/build-scratch/jars-$S/arcadedb-lib:/alib:ro" -v "$D:/work:ro" \
  eclipse-temurin:$J-jdk java -Xmx2g --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp "/alib/*" /work/RoundTrip.java /tmp/rt "$ARMS" 2>&1 \
  | grep -aE 'RESULT|#META|Exception in|^[[:space:]]+at com.arcadedb' | sed 's/^.*RESULT /RESULT /' > "$D/out/$S-$J.txt"; tail -n 8 "$D/out/$S-$J.txt"
