#!/usr/bin/env bash
# reruns: surreal l2 oltp (new x3, base x1) and qdrant l3s tiny (merge-482 tree)
O=$BUILD_SCRATCH/integ; QB=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/tools/quiet_build.sh
export BENCH_HOST=laptop BENCH_DATA=~/bench-data BENCH_CPUSET=8-11
retry() { # name cmd...
  n=$1; shift
  for t in $(seq 1 90); do
    NEED_GB=8 bash $QB "$@" > $O/$n.log 2>&1; rc=$?
    grep -q "another runner already holds" $O/$n.log && { sleep 30; continue; }
    break
  done
  echo "$(date +%T) $n rc=$rc" >> $O/progress.txt
}
NEWX=$BUILD_SCRATCH/wt-bump-sdd/benchmarks/experiments
BASEX=$BUILD_SCRATCH/wt-bump-sdd-base/benchmarks/experiments
for i in 1 2; do retry sdd-new$i python3 $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/build-scratch-scripts/sdd-smoke/wrap.py $NEWX -bump --lanes l2 --backends surrealdb_graph_server --scale micro --reps 1 --mem 4g --results-file rerun-new$i.jsonl; done
retry sdd-base1 python3 $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/build-scratch-scripts/sdd-smoke/wrap.py $BASEX - --lanes l2 --backends surrealdb_graph_server --scale micro --reps 1 --mem 4g --results-file rerun-base1.jsonl
cd $BUILD_SCRATCH/merge-482/benchmarks/experiments
export BENCH_CPUSET=12-15 BENCH_SPARSE_SOURCE=bigann BENCH_SPARSE_DATA=/data/bigann
retry nmq-l3s python3 runner.py --lanes l3s --backends qdrant_sparse,qdrant_sparse_uint8 --scale tiny --reps 1 --results-file nmq-l3s.jsonl
echo ALL-DONE >> $O/progress.txt
