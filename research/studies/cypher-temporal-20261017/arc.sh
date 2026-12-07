#!/usr/bin/env bash
# REMOVE WHEN: the temporal candidates are filed or dropped.
# arc.sh QUERIES.jsonl OUT.jsonl     env LIB (jar dir, default main a759246daa), JDK (25|21, default 25)
# runs TArc in one docker container named ctd-arc-<pid> on cores 12-15, -m 4g -Xmx2g, jars at /alib; output in OUT
set -eu
F=$(cd "$(dirname "$0")" && pwd); S=$HOME/build-scratch/ctd; mkdir -p "$S/cls" "$S/work"
LIB=${LIB:-$HOME/build-scratch/jars-a759246daa/arcadedb-lib}; JDK=${JDK:-25}
Q=$(readlink -f "$1"); O=$(readlink -f "$2"); T=$(mktemp -d "$S/work/run.XXXXXX")
cp "$Q" "$T/q.jsonl"
FL=(-Xms1g -Xmx2g); [ "$JDK" = 25 ] && FL+=(-XX:+UseCompactObjectHeaders)
D=(docker run --rm --user "$(id -u):$(id -g)" --cpuset-cpus 12-15 -m 4g --memory-swap 4g -e HOME=/w -v "$F:/w:ro" -v "$S:/s" -v "$LIB:/alib:ro" -w /w)
if [ ! -f "$S/cls/TArc.class" ] || [ "$F/TArc.java" -nt "$S/cls/TArc.class" ]; then
  nice -n 10 "${D[@]}" --name "ctd-javac-$$" eclipse-temurin:25-jdk javac --release 21 -nowarn -cp "/alib/*" -d /s/cls /w/TArc.java 2>&1 | grep -v '^Note' || true
fi
nice -n 10 "${D[@]}" --name "ctd-arc-$$" "eclipse-temurin:$JDK-jdk" java "${FL[@]}" --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp "/alib/*:/s/cls" TArc "/s/work/$(basename "$T")/db" "/s/work/$(basename "$T")/q.jsonl" "/s/work/$(basename "$T")/out.jsonl" 2>&1 | grep -E '^#META|Exception|ERROR' | head -5 || true
cp "$T/out.jsonl" "$O"; rm -rf "$T"
