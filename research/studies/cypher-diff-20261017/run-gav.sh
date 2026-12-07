#!/usr/bin/env bash
# REMOVE WHEN: the view differential (2026-10-20) is read. Builds /s/arc-db-gav-<sha> from the same data with a Graph Analytical View over
# N, Person, R, KNOWS (POSTSQL, MODE env, default SYNCHRONOUS) on jars-<SHA>, runs the four query sets of out-58e00054b1 on it (cores 14-15),
# outputs out-gav-<SHA>-<MODE>/<set>.arc.jsonl; compare with `python3 compare_idx.py out-gav-<SHA>-<MODE>` against the plain arm of 58e00054b1.
set -u; F=$(cd "$(dirname "$0")" && pwd); S=$HOME/build-scratch/cypher-diff; cd "$F"; SHA=${SHA:-58e00054b1}; M=${MODE:-SYNCHRONOUS}
export LIB=$HOME/build-scratch/jars-$SHA/arcadedb-lib ARC_CPUS=${ARC_CPUS:-14-15}
export POSTSQL="CREATE GRAPH ANALYTICAL VIEW g VERTEX TYPES (N, Person) EDGE TYPES (R, KNOWS) PROPERTIES (id, g, i, f, s, b, age, city, firstName) EDGE PROPERTIES (w, since) UPDATE MODE $M"
O=out-gav-$SHA-$M; DB=arc-db-gav-$SHA-$M; mkdir -p "$O"
rm -rf "${S:?}/$DB"; ./arc.sh build /s/$DB /s/data > "$O/build.log" 2>&1 || { echo BUILD-FAILED; tail -5 "$O/build.log"; exit 1; }
grep "#META" "$O/build.log"; export POSTSQL=""
for p in main:queries sem:queries_sem r2:queries_r2 y:queries_y; do
  cp "out-58e00054b1/${p#*:}.jsonl" "$S/work/_qg.jsonl"
  ./arc.sh run /s/$DB /s/work/_qg.jsonl /s/work/_rg.jsonl > "$O/${p%:*}.arc.log" 2>&1; cp "$S/work/_rg.jsonl" "$O/${p%:*}.arc.jsonl"; echo "${p%:*} $(wc -l < "$O/${p%:*}.arc.jsonl") $(grep -m1 '#META views' "$O/${p%:*}.arc.log")"
done
echo GAV-RUN-DONE
