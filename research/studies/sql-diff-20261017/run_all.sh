#!/usr/bin/env bash
# run_all.sh QUERIES.jsonl PREFIX  -> PREFIX.{arct,arci,arcs,duck,lite}.jsonl, then compare.  (all on cores 12-15, nice 10)
set -u
F=$(cd "$(dirname "$0")" && pwd); S=$HOME/build-scratch/sql-diff; mkdir -p "$S/work"
Q=$(readlink -f "$1"); P=$(readlink -f "$2"); R=${Q#$F/}; PR=${P#$F/}
for v in typed:arct idx:arci idxpost:arcp bk4:arcb bk4idx:arcx idxchurn:arcc schemaless:arcs; do
  "$F/arc.sh" run ${v%:*} /s/work/db-${v%:*} /w/${DATA:-out/data.json} "/w/$R" "/w/$PR.${v#*:}.jsonl" > "$P.${v#*:}.log" 2>&1
done
taskset -c ${ARC_CPUS:-12-15} nice -n 10 uv run --no-project --with duckdb python -I "$F/run_oracles.py" "$F/${DATA:-out/data.json}" "$Q" "$P" > "$P.oracles.log" 2>&1
uv run --no-project python -I "$F/compare.py" "$Q" "$P" -v
echo finished > "$P.done"
