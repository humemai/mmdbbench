#!/usr/bin/env bash
# arc2.sh CASES OUT MODE(tx|auto)   env: LIB (jars dir), JDK (25|21), TAG (db/cls dir tag)
# Runs Arc2 in docker on cores 12-15 (ARC_CPUS overrides; EDGEDECL and PRESQL, see src/Arc2.java) in a container named cwrite-arc-<pid> (so only this one is ever stopped).
set -eu
F=$(cd "$(dirname "$0")" && pwd); JDK=${JDK:-25}; TAG=${TAG:-main}
S=$HOME/build-scratch/cypher-writes; mkdir -p "$S/cls-$JDK-$TAG" "$S/db"
LIB=${LIB:-$HOME/build-scratch/jars-a759246daa/arcadedb-lib}
NAME=cwrite-arc-$$; echo "$NAME" >> "$F/out/containers.txt"
D=(docker run --rm --name "$NAME" --user "$(id -u):$(id -g)" --cpuset-cpus ${ARC_CPUS:-12-15} -e "EDGEDECL=${EDGEDECL:-}" -e "PRESQL=${PRESQL:-}" -e "REOPEN=${REOPEN:-}" -m 4g --memory-swap 4g -e HOME=/w -e QTMO=${QTMO:-20} -v "$F:/w" -v "$S:/s" -v "$S/cls-$JDK-$TAG:/w/cls" -v "$LIB:/alib:ro" -w /w)
IMG=eclipse-temurin:$JDK-jdk
if [ ! -f "$S/cls-$JDK-$TAG/Arc2.class" ] || [ "$F/src/Arc2.java" -nt "$S/cls-$JDK-$TAG/Arc2.class" ]; then
  nice -n 10 "${D[@]}" "$IMG" javac -nowarn -cp "/alib/*" -d /w/cls /w/src/Arc2.java 2>&1 | grep -v '^Note' || true
fi
CASES=$1; OUT=$2; MODE=${3:-tx}; start=0; : > "$OUT"
while :; do
  set +e
  nice -n 10 "${D[@]}" "$IMG" java -Xms512m -Xmx2g --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp "/alib/*:/w/cls" Arc2 /s/db/$JDK-$TAG-$MODE "/w/$CASES" "/w/$OUT" $start $MODE 2>&1 | grep -v -e '^WARNING' | tail -5
  rc=${PIPESTATUS[0]}; set -e
  [ "$rc" = 3 ] || break
  start=$(wc -l < "$OUT")   # a timeout record was written; restart a fresh JVM after it
done
echo "arc2 done rc=$rc lines=$(wc -l < "$OUT")"
