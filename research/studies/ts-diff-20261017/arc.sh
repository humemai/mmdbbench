#!/usr/bin/env bash
# REMOVE WHEN: the candidates are filed or dropped.
# arc.sh TAG DATADIR OUTFILE [REL,..]   runs Ts.java in docker (cores 12-15, 4g, Xmx2g, jars at /alib) -> OUTFILE.  env: LIB (jar dir), JDK (25|21), CANARY_SMALL
set -eu
F=$(cd "$(dirname "$0")" && pwd); S=$HOME/build-scratch/ts-diff; JDK=${JDK:-25}; mkdir -p "$S/cls$JDK" "$S/db"
LIB=${LIB:-$HOME/build-scratch/jars-a759246daa/arcadedb-lib}; JDK=${JDK:-25}; TAG=$1; D=$2; O=$3
X=(); [ "$JDK" = 25 ] && X=(-XX:+UseCompactObjectHeaders)
R=(docker run --rm --name "tsd-$TAG" --user "$(id -u):$(id -g)" --cpuset-cpus 12-15 -m 4g --memory-swap 4g -e HOME=/w -v "$F:/w" -v "$S:/s" -v "$LIB:/alib:ro" -w /w)
"${R[@]}" eclipse-temurin:$JDK-jdk javac --release 21 -nowarn -cp "/alib/*" -d /s/cls$JDK /w/src/Ts.java 2>&1 | grep -v '^Note' || true
exec nice -n 10 "${R[@]}" eclipse-temurin:$JDK-jdk java -Xms512m -Xmx2g "${X[@]}" --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp "/alib/*:/s/cls$JDK" Ts /s/db/$TAG "/w/$D/data.tsv" "/w/$D/queries.jsonl" "/w/$O" ${4:-M,M1,D}
