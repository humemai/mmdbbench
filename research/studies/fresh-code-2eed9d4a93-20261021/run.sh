#!/usr/bin/env bash
# REMOVE WHEN: the 2eed9d4a93 wrong-answer probe of 2026-10-21 is read and its drafts are filed or dropped.
# usage: run.sh SHA10 JDK PROGRAM(without .java) [ARGS...]  -> out/PROGRAM-SHA10-JDK.txt. Docker cores 12-15 only, -m 4g, nice 10, container fc2eed-*, behind quiet_build.sh.
HERE=$(cd "$(dirname "$0")" && pwd); B=$1; J=$2; S=$3; shift 3; X=""; [ "$J" = 25 ] && X="-XX:+UseCompactObjectHeaders"
mkdir -p "$HERE/out" ~/build-scratch/fc2eed; D=$(mktemp -d ~/build-scratch/fc2eed/run-XXXX)
NEED_GB=${NEED_GB:-6} $REPOS/humemai/arcadedb-embedded-python/.notes/bench/tools/quiet_build.sh \
docker run --rm --name fc2eed-$B-$J-$S-$$ --cpuset-cpus 12-15 -m 4g --user "$(id -u):$(id -g)" -e HOME=/d -w /d -v "$D:/d" -v ~/build-scratch/hunt-plugins/mongo-clib:/mlib:ro -v ~/build-scratch/jars-$B/arcadedb-lib:/alib:ro -v "$HERE:/src:ro" \
  eclipse-temurin:$J-jdk nice -n 10 java -Xmx2g $X --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -Dpolyglot.engine.WarnInterpreterOnly=false -cp '/alib/*:/mlib/*' /src/$S.java /d/db "$@" > "$HERE/out/$S-$B-$J.txt" 2>&1
rm -rf "$D"; grep -a -c . "$HERE/out/$S-$B-$J.txt"
