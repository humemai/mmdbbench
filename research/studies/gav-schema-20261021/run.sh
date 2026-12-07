#!/usr/bin/env bash
# REMOVE WHEN: see GavSchema.java.
# run.sh <sha10> <jdk> <mode SYNCHRONOUS|ASYNCHRONOUS> [filter] -> out/<sha10>-<jdk>-<mode>.txt   (cores 12-15 are ours: CPUS=12-13 or 14-15)
CPUS=${CPUS:-12-13}
HERE=$(cd "$(dirname "$0")" && pwd); B=$1; J=$2; M=$3; X=""; [ "$J" = 25 ] && X="-XX:+UseCompactObjectHeaders"
mkdir -p ~/build-scratch/gav-schema "$HERE/out"; D=$(mktemp -d ~/build-scratch/gav-schema/run-XXXX); F="$HERE/out/$B-$J-$M${TAG:+-$TAG}.txt"
nice -n 10 docker run --rm --name gschema-$B-$J-$M-$$ --cpuset-cpus "$CPUS" -m 3g --user "$(id -u):$(id -g)" -e HOME=/d -w /d -v "$D:/d" -v ~/build-scratch/jars-$B/arcadedb-lib:/alib:ro -v "$HERE:/src:ro" \
  eclipse-temurin:$J-jdk java -Xmx2g $X ${JX:-} --add-modules=jdk.incubator.vector -cp '/alib/*' /src/GavSchema.java /d/db $M "${4:-}" 2>&1 | grep -a --line-buffered -o "RESULT.*" > "$F"
rm -rf "$D"; grep -q "RESULT DONE" "$F" || { echo "INCOMPLETE OUTPUT ($(wc -l < "$F") lines), see $F"; exit 1; }; grep "SUMMARY" "$F"
