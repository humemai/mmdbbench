#!/usr/bin/env bash
# REMOVE WHEN: the gremlin-writes candidates are filed or dropped.
# dur.sh [LIB] [JDK] TAG : CorruptProbe (db.command("gremlin") without a transaction), container gwd-TAG-dur, output out/TAG/corrupt.txt
set -eu
F=$(cd "$(dirname "$0")" && pwd); S=$HOME/build-scratch/gremlin-writes
LIB=$HOME/build-scratch/${1:-jars-a759246daa}/arcadedb-lib; JDK=${2:-25}; TAG=${3:-cp}; O=$F/out/$TAG; mkdir -p "$O" "$S/cls/$TAG" "$S/work/$TAG"
FLAGS=(--add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -Xms512m -Xmx2g); [ "$JDK" = 25 ] && FLAGS+=(-XX:+UseCompactObjectHeaders)
dk() { local nm=$1; shift; docker run --rm --name "gwd-$TAG-$nm" --user "$(id -u):$(id -g)" --cpuset-cpus 12-15 -m 4g --memory-swap 4g -e HOME=/w -v "$F:/w" -v "$S:/s" -v "$LIB:/alib:ro" -w /w eclipse-temurin:$JDK-jdk "$@"; }
dk javac javac -nowarn -cp "/alib/*" -d /s/cls/$TAG /w/src/CorruptProbe.java 2>&1 | grep -v '^Note' || true
dk cp java "${FLAGS[@]}" -cp "/alib/*:/s/cls/$TAG" CorruptProbe /s/work/$TAG/cp 2>&1 | grep -E "^PROBE|Exception in thread" | sed 's/^PROBE //' | tee "$O/corrupt.txt"
