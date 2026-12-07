#!/usr/bin/env bash
# REMOVE WHEN: the algo-diff hunt is folded into issues-trail.md and its folder archived.
# micro.sh [LIB] [JDK] [SUB]: run the six micro graphs (triangleCount and pagerank) on one build.
set -u
F=$(cd "$(dirname "$0")" && pwd); LIB=${1:-$HOME/build-scratch/jars-a759246daa/arcadedb-lib}; JDK=${2:-25}; SUB=${3:-main-jdk25}
mkdir -p "$F/out/micro-$SUB"
for g in t1 t2 t3 t4 t5 t6; do
  "$F/run.sh" "$F/micro/$g.tsv" "$F/micro/q.jsonl" "$F/out/micro-$SUB/$g.jsonl" "$F/out/micro-$SUB/$g.rid" "$LIB" "$JDK" > "$F/out/micro-$SUB/$g.log" 2>&1
done
echo done > "$F/out/micro-$SUB/DONE"
