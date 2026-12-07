#!/usr/bin/env bash
# run_fixed.sh: the FIXED example 21 (worktree wt-ex21-gav) on the main-564 engine (3 runs, 67,500 nodes), 26.10.2 (2 runs), main-564 at default scale (1 run); logs/fixed/<label>.log, logs/fixed/DONE
# usage: NEED_GB=6 .notes/bench/tools/quiet_build.sh bash run_fixed.sh
set -u; R=$(cd "$(dirname "$0")" && pwd); B=$HOME/build-scratch/gav-bisect; OUT=$R/logs/fixed; mkdir -p "$OUT"; rm -f "$OUT/DONE" "$OUT/progress"
EX=$HOME/build-scratch/wt-ex21-gav/bindings/python/examples/21_graph_analytical_view_sql.py
declare -A JAR=( [main564]=$HOME/build-scratch/jars-564fcc964f/arcadedb-lib/arcadedb-engine-26.11.1-SNAPSHOT.jar [v26102]=$HOME/build-scratch/gav-restore-dbs/libs/lib-26.10.2/arcadedb-engine-26.10.2.jar )
run() { # label engine scale-args...
  local tag=$1 lab=$2; shift 2; local W=$B/wf-$lab; rm -rf "$W"; cp -al "$B/wheel" "$W"; rm -f "$W"/arcadedb_embedded/jars/arcadedb-engine-*.jar; cp "${JAR[$lab]}" "$W/arcadedb_embedded/jars/arcadedb-engine-26.11.1-SNAPSHOT.jar"
  local S=$B/runf-$tag; rm -rf "$S"; mkdir -p "$S"
  ( cd "$S" && PYTHONPATH=$W uv run --no-project --python 3.12 --with jpype1 python "$EX" --db-path "$S/db" "$@" ) > "$OUT/$tag.log" 2>&1
  echo "$tag rc=$?" >> "$OUT/progress"; rm -rf "$S" "$W"
}
S67="--base-cities 50000 --regions 40 --stale-growth-cities 12500 --sync-growth-cities 5000"
for k in 1 2 3; do run main564-67k-r$k main564 $S67; done
for k in 1 2; do run v26102-67k-r$k v26102 $S67; done
run main564-default main564
touch "$OUT/DONE"
