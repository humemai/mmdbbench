#!/usr/bin/env bash
# Phase B of the 26.11.1 rehearsal: every lane's ArcadeDB arms, candidate pair then 26.10.1 pair, per stage.
# ONLY=<regex over stage labels>, PAIRS="cand ref" (default both).
set -uo pipefail
W=$BUILD_SCRATCH/rehearsal-2611
S9=54721c49f
EXP=$W/wt/benchmarks/experiments
PY=$REPOS/humemai/arcadedb-embedded-python/.venv/bin/python
LOG=$W/logs; mkdir -p $LOG
ONLY="${ONLY:-.}"; PAIRS="${PAIRS:-cand ref}"
START=$(date +%s)
say() { echo "[$(date -Is)] $*" | tee -a $LOG/STATUS.txt; }

declare -A IMG=([cand]=arcadedb-c25:rehearsal-$S9 [ref]=arcadedb-c25:d36b4ca3a)
declare -A WHL=([cand]=$(ls $W/wheel/*.whl 2>/dev/null | head -1)
                [ref]=$BUILD_SCRATCH/repin-official-26101/wheel3/arcadedb_embedded-26.10.1-cp312-cp312-manylinux_2_34_x86_64.whl)
declare -A EMB=([cand]=rehearsal-dbbench-arcadedb:$S9 [ref]=rehearsal-dbbench-arcadedb:ref26101)
declare -A RF=([cand]=rehearsal2611_extra_cand_$S9.jsonl [ref]=rehearsal2611_extra_ref_d36b4ca3a.jsonl)
ORIG_EMB=$(docker images -q dbbench:arcadedb)
restore() { [ -n "$ORIG_EMB" ] && docker tag "$ORIG_EMB" dbbench:arcadedb; say "dbbench:arcadedb restored to $ORIG_EMB"; }
trap restore EXIT

busy_cpu() {  # instantaneous %CPU of java/python processes that are not ours
  top -b -n2 -d3 -w 512 | awk '/^top -/{n++} n==2 && ($12 ~ /^(java|python|python3)$/) {s+=$9} END{print int(s+0)}'
}
lock_free() { flock -n /tmp/dbbench-runner.lock true 2>/dev/null && { [ ! -e $HOME/.cache/dbbench-runner.lock ] || flock -n $HOME/.cache/dbbench-runner.lock true; }; }
gate() {
  local quiet=0
  while :; do
    if [ -e $HOME/build-scratch/.laptop-quiet ] && [ "$(stat -c %Y $HOME/build-scratch/.laptop-quiet)" -gt "$START" ]; then say "gate: fresh .laptop-quiet"; break; fi
    local b; b=$(busy_cpu)
    local others; others=$(docker ps -q | wc -l)
    if [ "$b" -lt 60 ] && [ "$others" -eq 0 ] && lock_free; then quiet=$((quiet+1)); else quiet=0; fi
    [ $quiet -ge 20 ] && { say "gate: 10 min quiet (java/python cpu ${b}%)"; break; }
    sleep 25
  done
}
pre_stage() {  # never start over another job
  while ! lock_free || [ "$(docker ps -q | wc -l)" -ne 0 ]; do say "waiting: another runner or container is up"; sleep 60; done
}

stage() {
  local label=$1; shift
  [[ $label =~ $ONLY ]] || return 0
  local -a envs=()
  while [[ $# -gt 0 && $1 != "--" ]]; do envs+=("$1"); shift; done
  shift
  for p in $PAIRS; do
    pre_stage
    docker tag "${EMB[$p]}" dbbench:arcadedb || { say "ABORT no ${EMB[$p]}"; exit 1; }
    say "START $label [$p] ${envs[*]:-}"
    ( cd $EXP && env BENCH_ALLOW_DEV=1 BENCH_DATA=$HOME/bench-data BENCH_HOST=laptop BENCH_CPUSET=4-11 \
        ARCADEDB_WHEEL="${WHL[$p]}" ARCADEDB_SERVER_IMAGE="${IMG[$p]}" "${envs[@]}" \
        "$PY" -u runner.py "$@" --reps 1 --tier sweep --workers 1 --results-file "${RF[$p]}" ) > "$LOG/$label.$p.log" 2>&1
    say "END   $label [$p] rc=$?"
  done
}

[ -n "${NOGATE:-}" ] || gate
say "phase B begins; pairs: $PAIRS; only: $ONLY"
S5=(arcadedb_sparse_embedded,arcadedb_sparse_embedded_fp32,arcadedb_sparse_embedded_nocompact,arcadedb_sparse_server,arcadedb_sparse_server_fp32)
G2=(arcadedb_graph_embedded,arcadedb_graph_server)
LDBC=(BENCH_GRAPH_SOURCE=ldbc BENCH_GRAPH_DATA=/data/ldbc)
stage 18a-tpch1-olap-heap2g-proxy BENCH_TPC_SF=1 BENCH_TPC_DATA=/data/tpch -- --lanes l1tpc --workloads olap --scale tpch1 --heap 2g --backends arcadedb_embedded
stage 18b-tpch1-olap-heap1g-proxy BENCH_TPC_SF=1 BENCH_TPC_DATA=/data/tpch -- --lanes l1tpc --workloads olap --scale tpch1 --heap 1g --backends arcadedb_embedded
for i in 1 2; do
stage 19-lifecycle-recheck-$i BENCH_LC_ITERS=5 BENCH_LC_WARMUP=2 -- --lanes lifecycle --workloads graph,graph_gav,sparse --scale lc10k --backends arcadedb_embedded
done
say ALL-DONE-3
