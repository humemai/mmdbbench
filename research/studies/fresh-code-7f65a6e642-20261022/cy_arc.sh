#!/usr/bin/env bash
# REMOVE WHEN: see run.sh. cy_arc.sh SHA10 QUERIES OUT [JDK]: TArc over the engine in jars-SHA10, container hunt-cyarc-*, cores 12-15, light.
set -eu
F=$(cd "$(dirname "$0")" && pwd); S=$HOME/build-scratch/hunt7f65; mkdir -p "$S/cls" "$S/w"; B=$1; Q=$(readlink -f "$2"); O=$(readlink -f "$3"); J=${4:-25}
T=$(mktemp -d "$S/w/run.XXXXXX"); cp "$Q" "$T/q.jsonl"
D=(docker run --rm --user "$(id -u):$(id -g)" --cpuset-cpus 12-15 -m 3g --memory-swap 3g -e HOME=/w -v "$F:/w:ro" -v "$S:/s" -v "$HOME/build-scratch/jars-$B/arcadedb-lib:/alib:ro" -w /w)
[ -f "$S/cls/TArc.class" ] && [ "$S/cls/TArc.class" -nt "$F/TArc.java" ] || nice -n 10 "${D[@]}" --name "hunt-cyjavac-$$" eclipse-temurin:25-jdk javac --release 21 -nowarn -cp "/alib/*" -d /s/cls /w/TArc.java 2>&1 | grep -v '^Note' || true
nice -n 10 "${D[@]}" --name "hunt-cyarc-$$" eclipse-temurin:$J-jdk java -Xms512m -Xmx1500m --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp "/alib/*:/s/cls" TArc "/s/w/$(basename "$T")/db" "/s/w/$(basename "$T")/q.jsonl" "/s/w/$(basename "$T")/out.jsonl" 2>&1 | grep -E '^#META|ERROR' | head -3 || true
cp "$T/out.jsonl" "$O"; rm -rf "$T"
