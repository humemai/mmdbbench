#!/usr/bin/env bash
# untimed ladybug 0.22.0 probes on the laptop (cores 8-15 via quiet_build); one cell each, sequential
set -u
QB=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/tools/quiet_build.sh
export BENCH_DATA=$REPOS/humemai/arcadedb-embedded-python/benchmarks/experiments/data BENCH_CPUSET=8-15 BENCH_HOST=laptop-ladybug-probe BENCH_INSTRUMENT=2026-11 HEAVY_CPUS=8-15
W=$HOME/build-scratch/ladybug-repin-run
run() { # name dir needgb args...
  local name=$1 dir=$2 need=$3; shift 3
  echo "=== $name $(date -u +%FT%TZ)"
  ( cd "$W/$dir" && NEED_GB=$need timeout 5400 "$QB" python3 runner.py "$@" --tier paper --reps 1 --results-file "$name.jsonl" ) > "$W/$name.log" 2>&1
  echo "rc=$? $name $(date -u +%FT%TZ)"
}
# 0.20.4 control: does the #129 crash reproduce in this harness (micro, mutation forced on)?
BENCH_DENSE_MUTATE=1 run ctl204-dense-micro exp204 4 --lanes l3d --backends ladybug_dense --scale micro
# graph lane, smallest scale
run lb22-graph-micro exp 4 --lanes l2 --backends ladybug_graph --scale micro
# e2 hybrid: ladybug_e2 (client image) and the composed embedded stack (dense image)
run lb22-e2 exp 12 --lanes e2 --workloads hybrid --backends ladybug_e2,composed_embedded_sqlite_lance_ladybug --scale e2
# dense small (1M vectors), the stage's real path incl. the 1,000-key mutation pass
run lb22-dense-small exp 16 --lanes l3d --backends ladybug_dense --scale small
echo ALL-DONE
