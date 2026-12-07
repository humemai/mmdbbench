#!/usr/bin/env bash
# REMOVE WHEN: the gremlin-writes candidates are filed or dropped.
# rerun.sh [LIB=jars-a759246daa|jars-e5040d0339] [JDK=25|21] [TAG] [N=2600] [SEED=20261017]    env CASES_IN=file.jsonl uses fixed cases instead of generating
# Differential Gremlin WRITE test: TinkerGraph (oracle) vs ArcadeGraph, per case a fresh tiny graph and ONE write traversal, canonical read-back, tx and auto modes.
# Docker cores 12-15, 4 GB, containers named gwd-TAG-tx / gwd-TAG-auto (remove only those by exact name). Scratch: ~/build-scratch/gremlin-writes. Results: out/TAG/
set -eu
F=$(cd "$(dirname "$0")" && pwd); S=$HOME/build-scratch/gremlin-writes
LIB=$HOME/build-scratch/${1:-jars-a759246daa}/arcadedb-lib; JDK=${2:-25}; TAG=${3:-main$JDK}; N=${4:-2600}; SEED=${5:-20261017}
O=$F/out/$TAG; mkdir -p "$O" "$S/work/$TAG" "$S/cls/$TAG"; cd "$F"
if [ -n "${CASES_IN:-}" ]; then cp "$CASES_IN" "$O/cases.jsonl"; else python3 -I gen_cases.py "$N" "$SEED" "$O/cases.jsonl" ${SET:-}; fi
FLAGS=(--add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -Xms512m -Xmx2g); [ "$JDK" = 25 ] && FLAGS+=(-XX:+UseCompactObjectHeaders)
dk() { local nm=$1; shift; docker run --rm --name "gwd-$TAG-$nm" --user "$(id -u):$(id -g)" --cpuset-cpus 12-15 -m 4g --memory-swap 4g -e HOME=/w -v "$F:/w" -v "$S:/s" -v "$LIB:/alib:ro" -w /w eclipse-temurin:$JDK-jdk "$@"; }
dk javac javac -nowarn -cp "/alib/*" -d /s/cls/$TAG /w/src/Gd.java /w/src/GW.java 2>&1 | grep -v '^Note' || true
for M in ${MODES:-tx auto cmd}; do
  dk $M java "${FLAGS[@]}" -cp "/alib/*:/s/cls/$TAG" GW /w/out/$TAG/cases.jsonl /w/out/$TAG/$M.jsonl /s/work/$TAG/$M $M ${QTMO:-10} 2>&1 | grep --line-buffered -v -E "LSMTreeIndex|^WARNING|^\[|Execution without|The following cause|For more information|To disable" | tee "$O/run-$M.log"
done
python3 -I compare.py "$O" > /dev/null
echo finished > "$O/done"
