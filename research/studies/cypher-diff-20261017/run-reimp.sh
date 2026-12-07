#!/usr/bin/env bash
# REMOVE WHEN: the export/import differential (2026-10-20) is read. Exports the plain arm's /s/arc-db (58e00054b1) to JSONL, imports it into
# /s/arc-db-reimp, runs the four query sets of out-58e00054b1 on it (cores 12-15); compare with compare_idx.py out-reimp-58e00054b1.
set -u; F=$(cd "$(dirname "$0")" && pwd); S=$HOME/build-scratch/cypher-diff; cd "$F"
export LIB=$HOME/build-scratch/jars-${SHA:-58e00054b1}/arcadedb-lib ARC_CPUS=12-15
O=${OUT:-out-reimp-58e00054b1}; mkdir -p "$O"
rm -rf "$S/arc-db-reimp" "$S/work/arc-export.jsonl.tgz"
./arc.sh reimport /s/arc-db-reimp /s/arc-db /s/work/arc-export.jsonl.tgz > "$O/build.log" 2>&1 || { echo REIMPORT-FAILED; tail -5 "$O/build.log"; exit 1; }
grep '#META' "$O/build.log"
for p in main:queries sem:queries_sem r2:queries_r2 y:queries_y; do
  cp "out-58e00054b1/${p#*:}.jsonl" "$S/work/_qr.jsonl"
  ./arc.sh run /s/arc-db-reimp /s/work/_qr.jsonl /s/work/_rr.jsonl > "$O/${p%:*}.arc.log" 2>&1; cp "$S/work/_rr.jsonl" "$O/${p%:*}.arc.jsonl"; echo "${p%:*} $(wc -l < "$O/${p%:*}.arc.jsonl")"
done
echo REIMP-RUN-DONE
