#!/usr/bin/env bash
# REMOVE WHEN: the gremlin-diff candidates are filed or dropped.
# mini.sh LIB JDK DATA.tsv QUERIES.tsv TAG   -- run a tiny graph + a few query lines (id<TAB>mode<TAB>query) on TinkerGraph and ArcadeDB, print the comparison
set -eu
F=$(cd "$(dirname "$0")" && pwd); S=$HOME/build-scratch/gremlin-diff
LIB=$HOME/build-scratch/$1/arcadedb-lib; JDK=$2; DATA=$(realpath "$3"); Q=$(realpath "$4"); TAG=$5
O=$F/out/mini-$TAG; mkdir -p "$O" "$S/work/mini-$TAG" "$S/cls/$JDK"
FLAGS=(--add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -Xmx1g); [ "$JDK" = 25 ] && FLAGS+=(-XX:+UseCompactObjectHeaders)
D=(docker run --rm --user "$(id -u):$(id -g)" --cpuset-cpus ${ARC_CPUS:-12-15} -m 4g --memory-swap 4g -e HOME=/w -v "$F:/w" -v "$S:/s" -v "$LIB:/alib:ro" -v "$DATA:/in/data.tsv:ro" -v "$Q:/in/q.tsv:ro" -w /w)
"${D[@]}" eclipse-temurin:$JDK-jdk javac -nowarn -cp "/alib/*" -d /s/cls/$JDK /w/src/Gd.java 2>&1 | grep -v '^Note' || true
"${D[@]}" eclipse-temurin:$JDK-jdk java "${FLAGS[@]}" -cp "/alib/*:/s/cls/$JDK" Gd /in/data.tsv /in/q.tsv /w/out/mini-$TAG/results.jsonl /s/work/mini-$TAG 10 2>&1 | grep -E "^(tink|arc|arcx) V=|Exception" || true
uv run --no-project python compare.py "$O/results.jsonl" "$O" >/dev/null
python3 - "$O/results.jsonl" <<'PY'
import json, sys
for l in open(sys.argv[1]):
    r = json.loads(l); print(r["id"], r["q"])
    for e in ("tink", "arc", "arcx", "arcg"):
        x = r[e]; print("   %-5s %s" % (e, (x.get("v", "") if x["s"] == "ok" else x["s"] + " " + x.get("c", "") + ": " + x.get("m", "")).replace("\n", " | ")[:200]))
PY
