#!/usr/bin/env bash
# REMOVE WHEN: the algo-diff hunt is folded into issues-trail.md and its folder archived.
# run.sh GRAPH.tsv QUERIES.jsonl OUT.jsonl RIDMAP.tsv [LIB] [JDK=25|21]   one container at a time, cores 12-15 only
set -eu
F=$(cd "$(dirname "$0")" && pwd); S=$HOME/build-scratch/algo-diff; mkdir -p "$S/cls25" "$S/cls21" "$S/db"
LIB=${5:-$HOME/build-scratch/jars-a759246daa/arcadedb-lib}; JDK=${6:-25}
IMG=eclipse-temurin:$JDK-jdk; NAME=gad-$$-$JDK
OPTS="-Xmx2g"; [ "$JDK" = 25 ] && OPTS="$OPTS -XX:+UseCompactObjectHeaders"
D=(docker run --rm --name "$NAME" --user "$(id -u):$(id -g)" --cpuset-cpus 12-15 -m 4g -e HOME=/w -v "$F:/w" -v "$S:/s" -v "$S/cls$JDK:/w/cls" -v "$LIB:/alib:ro" -w /w)
[ -f "$S/cls$JDK/Alg.class" ] && [ "$S/cls$JDK/Alg.class" -nt "$F/src/Alg.java" ] || "${D[@]}" "$IMG" javac -nowarn -cp "/alib/*" -d /w/cls /w/src/Alg.java 2>&1 | grep -v '^Note' || true
G=$(readlink -f "$1"); Q=$(readlink -f "$2"); O=$(readlink -f "$3"); R=$(readlink -f "$4")
exec "${D[@]}" -v "$G:/in/g.tsv:ro" -v "$Q:/in/q.jsonl:ro" -v "$(dirname "$O"):/o" -v "$(dirname "$R"):/r" "$IMG" java $OPTS --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp "/alib/*:/w/cls" Alg /in/g.tsv /s/db/d$JDK /in/q.jsonl "/o/$(basename "$O")" "/r/$(basename "$R")"
