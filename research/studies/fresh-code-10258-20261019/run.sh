#!/usr/bin/env bash
# REMOVE WHEN: the 10258 review is answered. usage: run.sh SHA10 JDK SCRIPT(without .java) ARGS...
HERE=$(cd "$(dirname "$0")" && pwd); B=$1; J=$2; S=$3; shift 3; X=""; [ "$J" = 25 ] && X="-XX:+UseCompactObjectHeaders"
D=$(mktemp -d ~/build-scratch/fresh-10258/run-XXXX)
docker run --rm --name f10258-$B-$J-$$ --cpuset-cpus 8-9 -m 3g --user "$(id -u):$(id -g)" -e HOME=/d -w /d -v "$D:/d" -v ~/build-scratch/jars-$B/arcadedb-lib:/alib:ro -v "$HERE:/src:ro" \
  eclipse-temurin:$J-jdk java -Xmx2g $X --add-modules=jdk.incubator.vector -Dpolyglot.engine.WarnInterpreterOnly=false -cp '/alib/*' /src/$S.java /d/db "$@" > "$HERE/out-$S-$B-$J.txt" 2>&1
rm -rf "$D"; grep -a -E "MISMATCH|TOTAL|java=|Exception|error" "$HERE/out-$S-$B-$J.txt" | head -${LINES_MAX:-40}
