#!/usr/bin/env bash
# REMOVE WHEN: the TIMESERIES findings are filed or ruled out. run.sh <sha10> <jdk>
HERE=$(cd "$(dirname "$0")" && pwd); B=$1; J=$2; X=""; [ "$J" = 25 ] && X="-XX:+UseCompactObjectHeaders"
D=$(mktemp -d ~/build-scratch/ts-alter-XXXX); mkdir -p "$HERE/out"; F="$HERE/out/$B-$J.txt"
docker run --rm --name tsalter-$B-$J-$$ --cpuset-cpus 10-11 -m 3g --user "$(id -u):$(id -g)" -e HOME=/d -w /d -v "$D:/d" -v ~/build-scratch/jars-$B/arcadedb-lib:/alib:ro -v "$HERE:/src:ro" \
  eclipse-temurin:$J-jdk java -Xmx2g $X --add-modules=jdk.incubator.vector -cp '/alib/*' /src/TsAlterDelete.java /d/db 2>&1 | grep -a -o "RESULT.*\|error:.*" > "$F"
rm -rf "$D"; grep -q "after reopen" "$F" || { echo "INCOMPLETE OUTPUT"; cat "$F"; exit 1; }
