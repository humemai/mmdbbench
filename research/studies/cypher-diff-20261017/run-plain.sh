#!/usr/bin/env bash
# REMOVE WHEN: superseded. run-plain.sh <sha10>: builds /s/arc-db-plain-<sha> from the same data on jars-<sha10> (cores 14-15), runs the four
# query sets of out-58e00054b1 on it -> out-plain-<sha>/<set>.arc.jsonl; compare with `python3 compare_idx.py out-plain-<sha>` (a regression
# check of a build against the plain arm of 58e00054b1: only the fixes it claims may change an answer).
set -u; F=$(cd "$(dirname "$0")" && pwd); S=$HOME/build-scratch/cypher-diff; cd "$F"; SHA=$1
export LIB=$HOME/build-scratch/jars-$SHA/arcadedb-lib ARC_CPUS=${ARC_CPUS:-14-15}
O=out-plain-$SHA; DB=arc-db-plain-$SHA; mkdir -p "$O"
rm -rf "${S:?}/$DB"; ./arc.sh build /s/$DB /s/data > "$O/build.log" 2>&1 || { echo BUILD-FAILED; tail -5 "$O/build.log"; exit 1; }
for p in main:queries sem:queries_sem r2:queries_r2 y:queries_y; do
  cp "out-58e00054b1/${p#*:}.jsonl" "$S/work/_qp.jsonl"
  ./arc.sh run /s/$DB /s/work/_qp.jsonl /s/work/_rp.jsonl > "$O/${p%:*}.arc.log" 2>&1; cp "$S/work/_rp.jsonl" "$O/${p%:*}.arc.jsonl"; echo "${p%:*} $(wc -l < "$O/${p%:*}.arc.jsonl")"
done
rm -rf "${S:?}/$DB"; echo PLAIN-RUN-DONE
