#!/usr/bin/env bash
# REMOVE WHEN: see TsAsync.java. run.sh <sha10> <jdk> [path-regex] -> out/<sha10>-<jdk>.txt  (cores 6-7 only)
HERE=$(cd "$(dirname "$0")" && pwd); B=$1; J=$2; X=""; [ "$J" = 25 ] && X="-XX:+UseCompactObjectHeaders"
D=$(mktemp -d ~/build-scratch/ts-async-XXXX); mkdir -p "$HERE/out"; F="$HERE/out/$B-$J.txt"
nice -n 10 docker run --rm --name tsasync-$B-$J-$$ --cpuset-cpus 6-7 -m 3g --user "$(id -u):$(id -g)" -e HOME=/d -w /d -v "$D:/d" -v ~/build-scratch/jars-$B/arcadedb-lib:/alib:ro -v "$HERE:/src:ro" \
  eclipse-temurin:$J-jdk java -Xmx2g $X --add-modules=jdk.incubator.vector -cp '/alib/*' /src/TsAsync.java /d/db ${3:-.*} > "$D/raw.log" 2>&1
grep -a -o "RESULT.*\|error:.*" "$D/raw.log" > "$F"; cp "$D/raw.log" "$HERE/out/$B-$J.raw.log"; rm -rf "$D"
grep -q "RESULT done" "$F" || { echo "INCOMPLETE OUTPUT"; tail -30 "$F"; exit 1; }
