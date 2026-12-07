#!/usr/bin/env bash
# REMOVE WHEN: the list-grouping-key issue is filed and verified on its fix. usage: run.sh SHA10 JDK [JFR]
HERE=$(cd "$(dirname "$0")" && pwd); SHA=$1; J=$2; LIB=$HOME/build-scratch/jars-$SHA/arcadedb-lib
X=""; [ "$J" = 25 ] && X="-XX:+UseCompactObjectHeaders"; [ -n "${3:-}" ] && X="$X -XX:StartFlightRecording=filename=/d/lk.jfr,settings=profile"
D=$(mktemp -d ~/build-scratch/lk-XXXX); mkdir -p "$HERE/out"
docker run --rm --name lk-$J-$$ --cpuset-cpus 4-7 -m 4g --user "$(id -u):$(id -g)" -e HOME=/d -w /d -v "$D:/d" -v "$LIB:/alib:ro" -v "$HERE:/src:ro" \
  eclipse-temurin:$J-jdk java -Xmx2g $X --add-modules=jdk.incubator.vector -cp '/alib/*' /src/ListGroupingKey.java /d 2>&1 | grep -a "^RESULT" > "$HERE/out/$SHA-$J.txt"
[ -n "${3:-}" ] && cp "$D/lk.jfr" "$HERE/out/$SHA-$J.jfr"
rm -rf "$D"; cat "$HERE/out/$SHA-$J.txt"
