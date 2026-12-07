#!/usr/bin/env bash
# REMOVE WHEN: see RoundTripFix.java. run.sh <sha10> <jdk> [arms] -> out/fix-<sha10>-<jdk>.txt (arms default full,json,iso)
set -u; D=$(cd "$(dirname "$0")" && pwd); S=$1; J=$2; ARMS=${3:-full,json,iso}; DROP=${4:-}; TAG=${5:-fix}; mkdir -p "$D/out"
nice -n 10 docker run --rm --user "$(id -u):$(id -g)" -e HOME=/tmp -w /tmp --cpuset-cpus 2-5 -m 3g -v "$HOME/build-scratch/jars-$S/arcadedb-lib:/alib:ro" -v "$D:/work:ro" \
  eclipse-temurin:$J-jdk java -Xmx2g --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp "/alib/*" /work/RoundTripFix.java /tmp/rt "$ARMS" $DROP 2>&1 \
  | grep -aE 'RESULT|#META|Exception in|^[[:space:]]+at com.arcadedb' | sed 's/^.*RESULT /RESULT /' > "$D/out/$TAG-$S-$J.txt"; tail -n 8 "$D/out/$TAG-$S-$J.txt"
