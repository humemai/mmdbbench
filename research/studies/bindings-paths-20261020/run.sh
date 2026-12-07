#!/usr/bin/env bash
# REMOVE WHEN: see paths.py. run.sh SET... (main sem r2 y): each set on its own copy of arc-db-26102 (built by Arc.java with the 26.10.2 jars, the
# bindings' engine), in parallel, cores 12-15 -> out/<set>.jsonl
set -u; H=$(cd "$(dirname "$0")" && pwd); R=$(cd "$H/../../../.." && pwd); CD=$H/../cypher-diff-20261017; S=$HOME/build-scratch/cypher-diff; mkdir -p "$H/out"
declare -A QF=([main]=queries [sem]=queries_sem [r2]=queries_r2 [y]=queries_y)
for s in "$@"; do
  rm -rf "$S/py-$s"; cp -r "$S/arc-db-26102" "$S/py-$s"
  (cd "$R" && taskset -c 12-15 nice -n 10 uv run python "$H/paths.py" "$S/py-$s" "$CD/out-58e00054b1/${QF[$s]}.jsonl" "$CD/out-58e00054b1/$s.arc.jsonl" "$H/out/$s.jsonl" > "$H/out/$s.log" 2>&1; rm -rf "$S/py-$s"; echo "$s $(wc -l < "$H/out/$s.jsonl")") &
done; wait; echo PATHS-DONE
