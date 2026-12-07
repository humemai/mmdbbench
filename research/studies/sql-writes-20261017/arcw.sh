#!/usr/bin/env bash
# REMOVE WHEN: the sql-writes candidates are filed or dropped.
# arcw.sh CASES OUT MODE(prop|catch) IDX(0|1)   env: LIB (jars), JDK (25|21), TAG (db/cls tag), QTMO
# Runs SqlW in docker on cores 12-15 (-m 4g, -Xmx2g, jars at /alib) in a container named swd-arc-<pid>; only that name is ever stopped.
set -eu
F=$(cd "$(dirname "$0")" && pwd); JDK=${JDK:-25}; TAG=${TAG:-main}
S=$HOME/build-scratch/sql-writes; mkdir -p "$S/cls-$JDK-$TAG" "$S/db" "$F/out"
LIB=${LIB:-$HOME/build-scratch/jars-a759246daa/arcadedb-lib}
NAME=swd-arc-$$-$RANDOM; echo "$NAME" >> "$F/out/containers.txt"
D=(docker run --rm --name "$NAME" --user "$(id -u):$(id -g)" --cpuset-cpus ${ARC_CPUS:-12-15} -m 4g --memory-swap 4g -e HOME=/w -e QTMO=${QTMO:-20} -e FRESH=${FRESH:-0} -v "$F:/w" -v "$S:/s" -v "$S/cls-$JDK-$TAG:/w/cls" -v "$LIB:/alib:ro" -w /w)
IMG=eclipse-temurin:$JDK-jdk
FLAGS=(-Xms512m -Xmx2g --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED)
[ "$JDK" = 25 ] && FLAGS+=(-XX:+UseCompactObjectHeaders)
if [ ! -f "$S/cls-$JDK-$TAG/SqlW.class" ] || [ "$F/src/SqlW.java" -nt "$S/cls-$JDK-$TAG/SqlW.class" ]; then
  nice -n 10 "${D[@]}" "$IMG" javac -nowarn -cp "/alib/*" -d /w/cls /w/src/SqlW.java 2>&1 | grep -v '^Note' || true
fi
CASES=$1; OUT=$2; MODE=${3:-prop}; IDX=${4:-0}; start=0; : > "$OUT"
while :; do
  set +e
  nice -n 10 "${D[@]}" "$IMG" java "${FLAGS[@]}" -cp "/alib/*:/w/cls" SqlW /s/db/$JDK-$TAG-$MODE-$IDX "/w/$CASES" "/w/$OUT" $start $MODE $IDX 2>&1 | grep -v -e '^WARNING' | tail -5
  rc=${PIPESTATUS[0]}; set -e
  [ "$rc" = 3 ] || break
  start=$(wc -l < "$OUT")   # a TIMEOUT record was written; restart a fresh JVM after it
done
echo "arcw done rc=$rc lines=$(wc -l < "$OUT")"
