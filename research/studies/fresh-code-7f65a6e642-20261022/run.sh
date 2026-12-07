#!/usr/bin/env bash
# REMOVE WHEN: the 7f65a6e642 fresh-code hunt of 2026-10-22 is read and its drafts are filed or dropped.
# usage: run.sh SHA10 JDK PROGRAM(without .java) [ARGS...] -> out/PROGRAM-SHA10-JDK.txt. Docker cores 12-15, -m 4g, nice 10, container hunt-7f65-*, behind quiet_build.sh.
HERE=$(cd "$(dirname "$0")" && pwd); B=$1; J=$2; S=$3; shift 3; X=""; [ "$J" = 25 ] && X="-XX:+UseCompactObjectHeaders"
mkdir -p "$HERE/out" ~/build-scratch/hunt7f65; D=$(mktemp -d ~/build-scratch/hunt7f65/run-XXXX)
Q=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/tools/quiet_build.sh; [ -n "${LIGHT:-}" ] && Q=""  # LIGHT=1: small probe, runs directly niced on cores 12-15
NEED_GB=${NEED_GB:-6} $Q \
docker run --rm --name hunt-7f65-$B-$J-$S-$$ --cpuset-cpus 12-15 -m 4g --user "$(id -u):$(id -g)" -e HOME=/d -w /d -v "$D:/d" -v ~/build-scratch/hunt-plugins/mongo-clib:/mlib:ro -v ~/build-scratch/jars-$B/arcadedb-lib:/alib:ro -v "$HERE:/src:ro" \
  eclipse-temurin:$J-jdk nice -n 10 java -Xmx2g ${JOPTS:-} $X --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -Dpolyglot.engine.WarnInterpreterOnly=false -cp '/alib/*:/mlib/*' /src/$S.java /d/db "$@" > "$HERE/out/$S-$B-$J.txt" 2>&1
rm -rf "$D"; grep -a -c . "$HERE/out/$S-$B-$J.txt"
