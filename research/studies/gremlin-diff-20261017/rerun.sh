#!/usr/bin/env bash
# REMOVE WHEN: the gremlin-diff candidates are filed or dropped.
# rerun.sh [LIB=jars-a759246daa|jars-e5040d0339] [JDK=25|21] [TAG] [N=4000] [SEED=20261017]
# Differential Gremlin test: TinkerGraph (oracle) vs ArcadeDB, same seeded graph + same seeded queries, one JVM, docker cores 12-15, 4 GB.
# Scratch DBs in ~/build-scratch/gremlin-diff. Results: out/TAG/{results.jsonl,summary.txt,candidates.jsonl,run.log}
set -eu
F=$(cd "$(dirname "$0")" && pwd); S=$HOME/build-scratch/gremlin-diff
LIB=$HOME/build-scratch/${1:-jars-a759246daa}/arcadedb-lib; JDK=${2:-25}; TAG=${3:-main$JDK}; N=${4:-4000}; SEED=${5:-20261017}
O=$F/out/$TAG; mkdir -p "$O" "$S/data" "$S/work/$TAG" "$S/cls/$JDK"; cd "$F"
uv run --no-project python gen_data.py "$S/data" 7
uv run --no-project python gen_queries.py "$S/data/queries.tsv" "$N" "$SEED"
FLAGS=(--add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -Xms512m -Xmx2g); [ "$JDK" = 25 ] && FLAGS+=(-XX:+UseCompactObjectHeaders)
D=(docker run --rm --user "$(id -u):$(id -g)" --cpuset-cpus ${ARC_CPUS:-12-15} -m 4g --memory-swap 4g -e HOME=/w -v "$F:/w" -v "$S:/s" -v "$LIB:/alib:ro" -w /w)
"${D[@]}" eclipse-temurin:$JDK-jdk javac -nowarn -cp "/alib/*" -d /s/cls/$JDK /w/src/Gd.java 2>&1 | grep -v '^Note' || true
nice -n 10 "${D[@]}" eclipse-temurin:$JDK-jdk java "${FLAGS[@]}" -cp "/alib/*:/s/cls/$JDK" Gd /s/data/data.tsv /s/data/queries.tsv /w/out/$TAG/results.jsonl /s/work/$TAG ${QTMO:-10} 2>&1 | grep --line-buffered -v -E "LSMTreeIndex|^WARNING|^\[|Execution without|The following cause|For more information|To disable" | tee "$O/run.log"
cp "$S/data/queries.tsv" "$O/queries.tsv"
uv run --no-project python compare.py "$O/results.jsonl" "$O"
