#!/usr/bin/env bash
# REMOVE WHEN: the engine-ro-iso 2026-10-21 study is read and its drafts are filed or dropped.
# usage: run.sh SHA10 JDK PROGRAM(without .java) [ARGS...]  -> out/PROGRAM-SHA10-JDK.txt. Docker cores 4,5,8,9 only, nice 10, container name eri-*, small heap.
HERE=$(cd "$(dirname "$0")" && pwd); B=$1; J=$2; S=$3; shift 3; X=""; [ "$J" = 25 ] && X="-XX:+UseCompactObjectHeaders"
mkdir -p "$HERE/out" ~/build-scratch/eri; D=$(mktemp -d ~/build-scratch/eri/run-XXXX)
docker run --rm --name eri-$B-$J-$S-$$ --cpuset-cpus 4,5,8,9 -m 2g --user "$(id -u):$(id -g)" -e HOME=/d -w /d -v "$D:/d" -v ~/build-scratch/jars-$B/arcadedb-lib:/alib:ro -v "$HERE:/src:ro" \
  eclipse-temurin:$J-jdk nice -n 10 java -Xmx512m $X --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -Dpolyglot.engine.WarnInterpreterOnly=false -cp '/alib/*' /src/$S.java /d/db "$@" > "$HERE/out/$S-$B-$J.txt" 2>&1
rm -rf "$D"; grep -a -c . "$HERE/out/$S-$B-$J.txt"
