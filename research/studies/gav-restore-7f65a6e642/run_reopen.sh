#!/usr/bin/env bash
# run_reopen.sh: ex21_reopen_probe.py (67,500 nodes) on four engines, N interleaved runs each (N=3 default); logs in logs/reopen/<label>-r<k>.log, logs/reopen/DONE at the end
# usage: NEED_GB=6 .notes/bench/tools/quiet_build.sh bash run_reopen.sh
set -u; R=$(cd "$(dirname "$0")" && pwd); B=$HOME/build-scratch/gav-bisect; OUT=$R/logs/reopen; mkdir -p "$OUT"; rm -f "$OUT/DONE"
N=${N:-3}
declare -A JAR=( [lastgood]=$B/engine-6919aa3cec.jar [firstbad]=$B/engine-ffc4de1c4c.jar [main564]=$HOME/build-scratch/jars-564fcc964f/arcadedb-lib/arcadedb-engine-26.11.1-SNAPSHOT.jar [v26102]=$HOME/build-scratch/gav-restore-dbs/libs/lib-26.10.2/arcadedb-engine-26.10.2.jar )
for k in $(seq 1 "$N"); do for lab in lastgood firstbad main564 v26102; do
  W=$B/wr-$lab; rm -rf "$W"; cp -al "$B/wheel" "$W"; rm -f "$W"/arcadedb_embedded/jars/arcadedb-engine-*.jar; cp "${JAR[$lab]}" "$W/arcadedb_embedded/jars/arcadedb-engine-26.11.1-SNAPSHOT.jar"
  S=$B/runr-$lab-$k; rm -rf "$S"; mkdir -p "$S"
  ( cd "$S" && PYTHONPATH=$W uv run --no-project --python 3.12 --with jpype1 python "$R/ex21_reopen_probe.py" --db-path "$S/db" --base-cities 50000 --regions 40 --stale-growth-cities 12500 --sync-growth-cities 5000 ) > "$OUT/$lab-r$k.log" 2>&1
  echo "$lab r$k rc=$?" >> "$OUT/progress"
  rm -rf "$S" "$W"
done; done
touch "$OUT/DONE"
