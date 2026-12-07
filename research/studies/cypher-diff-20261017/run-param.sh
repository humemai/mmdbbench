#!/usr/bin/env bash
# REMOVE WHEN: the parameter differential (2026-10-20) is read. The four query sets of out-58e00054b1 with their literals turned into
# parameters (paramize.py), run on the plain database /s/arc-db with jars-<SHA> (cores 14-15); compare with
# `python3 compare_idx.py out-param-<SHA>` against the literal answers of the plain arm.
set -u; F=$(cd "$(dirname "$0")" && pwd); S=$HOME/build-scratch/cypher-diff; cd "$F"; SHA=${SHA:-58e00054b1}
export LIB=$HOME/build-scratch/jars-$SHA/arcadedb-lib ARC_CPUS=14-15; O=out-param-$SHA; mkdir -p "$O"
for p in main:queries sem:queries_sem r2:queries_r2 y:queries_y; do
  python3 -I paramize.py "out-58e00054b1/${p#*:}.jsonl" "$O/${p#*:}.jsonl"
  cp "$O/${p#*:}.jsonl" "$S/work/_qp.jsonl"
  ./arc.sh run /s/arc-db /s/work/_qp.jsonl /s/work/_rp.jsonl > "$O/${p%:*}.arc.log" 2>&1; cp "$S/work/_rp.jsonl" "$O/${p%:*}.arc.jsonl"; echo "${p%:*} $(wc -l < "$O/${p%:*}.arc.jsonl")"
done
echo PARAM-RUN-DONE
