#!/usr/bin/env bash
# REMOVE WHEN: the algo-diff hunt is folded into issues-trail.md and its folder archived.
# go.sh [LIB] [JDK] [OUTSUB]  : all graphs, one container at a time (cores 12-15), then the checker.
set -u
F=$(cd "$(dirname "$0")" && pwd); LIB=${1:-$HOME/build-scratch/jars-a759246daa/arcadedb-lib}; JDK=${2:-25}; SUB=${3:-main-jdk25}
NX="uv run --no-project --with networkx python -I"
# seed n deg mode
SPECS=("1 20 1.2 int" "2 30 6 int" "3 60 2.5 float" "4 200 3 geo" "5 200 3 neg" "6 800 1.3 int" "7 2000 3 float" "8 2000 10 int" "9 60 5 geo" "10 500 4 neg" "11 40 3 int" "12 100 2 geo")
[ "${SPECSET:-A}" = B ] && SPECS=("101 25 1.0 int" "102 50 8 float" "103 150 2 geo" "104 150 6 neg" "105 400 1.5 geo" "106 1000 2 int" "107 1500 5 float" "108 2000 1.0 int" "109 120 3 neg" "110 300 10 geo" "111 70 4 float" "112 1800 4 geo")
for sp in "${SPECS[@]}"; do
  set -- $=sp 2>/dev/null || true
  read -r seed n deg mode <<<"$sp"
  D=$F/out/g$seed; mkdir -p "$D"
  [ -f "$D/q.jsonl" ] || $NX "$F/algo_diff.py" gen "$D" "$seed" "$n" "$deg" "$mode"
  D2=$F/out/$SUB/g$seed; mkdir -p "$D2"; cp "$D"/{graph.json,meta.json,q.jsonl} "$D2"/
  "$F/run.sh" "$D/g.tsv" "$D/q.jsonl" "$D2/out.jsonl" "$D2/rid.tsv" "$LIB" "$JDK" > "$D2/run.log" 2>&1
  $NX "$F/algo_diff.py" check "$D2" > "$D2/check.txt" 2>&1
done
echo done > "$F/out/$SUB/DONE"
