#!/usr/bin/env bash
# REMOVE WHEN: the candidates in out/summary.txt are filed or dropped.
# repro.sh SCRIPT [TAG]   runs src/Repro.java on SCRIPT (see header of Repro.java). env: LIB (jar dir), JDK (25|21)
set -eu
F=$(cd "$(dirname "$0")" && pwd); S=$HOME/build-scratch/ts-diff; JDK=${JDK:-25}; mkdir -p "$S/rcls$JDK" "$S/db"
LIB=${LIB:-$HOME/build-scratch/jars-a759246daa/arcadedb-lib}; N=tsd-r$$
X=(); [ "$JDK" = 25 ] && X=(-XX:+UseCompactObjectHeaders)
R=(docker run --rm --name "$N" --user "$(id -u):$(id -g)" --cpuset-cpus 12-15 -m 4g --memory-swap 4g -e HOME=/w -v "$F:/w" -v "$S:/s" -v "$LIB:/alib:ro" -w /w)
"${R[@]}" eclipse-temurin:$JDK-jdk javac --release 21 -nowarn -cp "/alib/*" -d /s/rcls$JDK /w/src/Repro.java 2>&1 | grep -v '^Note' || true
"${R[@]/#tsd-/tsd-}" eclipse-temurin:$JDK-jdk java -Xmx2g "${X[@]}" --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp "/alib/*:/s/rcls$JDK" Repro /s/db/r${2:-x}$$ "/w/$1" 2>&1 | grep -v "INFO\|WARN\|graalvm\|polyglot\|Truffle\|JVMCI\|log.file\|runtime compilation"
