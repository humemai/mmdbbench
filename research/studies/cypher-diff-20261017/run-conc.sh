#!/usr/bin/env bash
# REMOVE WHEN: the concurrency differential (2026-10-20) is read. CONC=4 threads on one database, each running a query set in its
# own order, on the plain database (/s/arc-db) and on the view database (arc-db-gav-58e00054b1-SYNCHRONOUS), jars 58e00054b1,
# cores 12-15; outputs out-conc-58e00054b1/<db>-<set>.arc.jsonl.t<i>; compare with compare_conc.py against each database's
# single-threaded answers (out-58e00054b1/ and out-gav-58e00054b1-SYNCHRONOUS/).
set -u; F=$(cd "$(dirname "$0")" && pwd); S=$HOME/build-scratch/cypher-diff; cd "$F"
export LIB=$HOME/build-scratch/jars-58e00054b1/arcadedb-lib ARC_CPUS=12-15 CONC=4; O=out-conc-58e00054b1; mkdir -p "$O"
for db in plain:arc-db gav:arc-db-gav-58e00054b1-SYNCHRONOUS; do
  for p in main:queries sem:queries_sem r2:queries_r2 y:queries_y; do
    cp "out-58e00054b1/${p#*:}.jsonl" "$S/work/_qc.jsonl"
    ./arc.sh run /s/${db#*:} /s/work/_qc.jsonl /s/work/_rc.jsonl > "$O/${db%:*}-${p%:*}.log" 2>&1
    for t in 0 1 2 3; do cp "$S/work/_rc.jsonl.t$t" "$O/${db%:*}-${p%:*}.arc.jsonl.t$t"; done
    echo "${db%:*} ${p%:*} done"
  done
done
echo CONC-DONE
