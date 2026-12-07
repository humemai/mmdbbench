#!/usr/bin/env bash
# REMOVE WHEN: the low-RAM differential (2026-10-20) is read. Runs the four query sets of out-58e00054b1 on a copy of /s/arc-db (58e00054b1)
# with the engine's low-ram profile and a 1 MB page cache (16 pages of 64 KB, statement and plan caches of 16), cores 12-15;
# compare with compare_idx.py out-lowram-58e00054b1 (same RIDs: a file copy).
set -u; F=$(cd "$(dirname "$0")" && pwd); S=$HOME/build-scratch/cypher-diff; cd "$F"
export LIB=$HOME/build-scratch/jars-${SHA:-58e00054b1}/arcadedb-lib ARC_CPUS=12-15 JOPTS="${LOWRAM:--Darcadedb.profile=low-ram -Darcadedb.maxPageRAM=1}"
O=${OUT:-out-lowram-58e00054b1}; mkdir -p "$O"
rm -rf "$S/arc-db-lowram"; cp -r "$S/arc-db" "$S/arc-db-lowram"
for p in main:queries sem:queries_sem r2:queries_r2 y:queries_y; do
  cp "out-58e00054b1/${p#*:}.jsonl" "$S/work/_ql.jsonl"
  ./arc.sh run /s/arc-db-lowram /s/work/_ql.jsonl /s/work/_rl.jsonl > "$O/${p%:*}.arc.log" 2>&1; cp "$S/work/_rl.jsonl" "$O/${p%:*}.arc.jsonl"; echo "${p%:*} $(wc -l < "$O/${p%:*}.arc.jsonl")"
done
rm -rf "$S/arc-db-lowram"; echo LOWRAM-RUN-DONE
