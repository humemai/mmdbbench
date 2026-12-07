#!/usr/bin/env bash
# REMOVE WHEN: see GavLightFuzz.java. run_min.sh <sha10> <jdk> [cpus]: MergeDel on one build, output out/min-<sha>-<jdk>.txt.
H=$(cd "$(dirname "$0")" && pwd); S=$1; J=$2; C=${3:-${ARC_CPUS:-10-11}}; X=""; [ "$J" = 25 ] && X="-XX:+UseCompactObjectHeaders"; mkdir -p "$H/out"
D=$(mktemp -d ~/build-scratch/view-light-fuzz/min-XXXX)
docker run --rm --cpuset-cpus "$C" -m 2g --user "$(id -u):$(id -g)" -e HOME=/d -w /d -v "$D:/d" -v ~/build-scratch/jars-$S/arcadedb-lib:/alib:ro -v "$H:/src:ro" \
  eclipse-temurin:$J-jdk java -Xmx1g $X --add-modules=jdk.incubator.vector -cp '/alib/*' /src/MergeDel.java /d/db 2>&1 | grep -a -E "^engine|RESULT|Exception" > "$H/out/mergedel-$S-$J.txt"
rm -rf "${D:?}"; cat "$H/out/mergedel-$S-$J.txt"
