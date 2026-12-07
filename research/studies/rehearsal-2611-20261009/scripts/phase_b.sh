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
declare -A RF=([cand]=rehearsal2611_cand_$S9.jsonl [ref]=rehearsal2611_ref_d36b4ca3a.jsonl)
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
G2=(arcadedb_graph_embedded,arcadedb_graph_server)
LDBC=(BENCH_GRAPH_SOURCE=ldbc BENCH_GRAPH_DATA=/data/ldbc)
stage 01-l2-oltp-micro -- --lanes l2 --workloads oltp --scale micro --backends "${G2[@]}"
stage 02-l2-oltp-sf1 "${LDBC[@]}" -- --lanes l2 --workloads oltp --scale sf1 --backends "${G2[@]}"
stage 03-l2-olap-micro -- --lanes l2 --workloads olap --scale micro --backends "${G2[@]}"
stage 04-l2-olap-sf1full-capped "${LDBC[@]}" BENCH_GRAPH_MSG_LIMIT=30000 BENCH_GRAPH_PERSON_LIMIT=2000 BENCH_GAV=0 \
  -- --lanes l2 --workloads olap --scale sf1full --mem 16g --heap 8g --backends "${G2[@]}"
stage 04b-l2-olap-sf1full-capped-gav "${LDBC[@]}" BENCH_GRAPH_MSG_LIMIT=30000 BENCH_GRAPH_PERSON_LIMIT=2000 \
  -- --lanes l2 --workloads olap --scale sf1full --mem 16g --heap 8g --backends "${G2[@]}"
stage 05-l1tpc-micro BENCH_TPC_SF=0.01 BENCH_TPC_DATA=/data/tpch -- --lanes l1tpc --workloads oltp,olap --scale micro --backends arcadedb_embedded,arcadedb_server
stage 06-l1tpc-tpch1 BENCH_TPC_SF=1 BENCH_TPC_DATA=/data/tpch -- --lanes l1tpc --workloads oltp,olap --scale tpch1 --backends arcadedb_embedded,arcadedb_server
D4=(arcadedb_dense_embedded,arcadedb_dense_server,arcadedb_dense_embedded_int8,arcadedb_dense_server_int8)
stage 07-l3d-micro -- --lanes l3d --workloads search --scale micro --backends "${D4[@]}"
stage 08-l3d-small BENCH_DENSE_DATA=/data/dense1m BENCH_DENSE_M=32 -- --lanes l3d --workloads search --scale small --backends "${D4[@]}"
S5=(arcadedb_sparse_embedded,arcadedb_sparse_embedded_fp32,arcadedb_sparse_embedded_nocompact,arcadedb_sparse_server,arcadedb_sparse_server_fp32)
SP=(BENCH_SPARSE_SOURCE=bigann BENCH_SPARSE_DATA=/data/bigann)
stage 09-l3s-tiny "${SP[@]}" -- --lanes l3s --workloads search --scale tiny --backends "${S5[@]}"
stage 10-l3s-small "${SP[@]}" -- --lanes l3s --workloads search --scale small --backends "${S5[@]}"
stage 11-l4-ts100 BENCH_TS_SETTLE_S=90 -- --lanes l4 --workloads ingest --scale ts100 --backends arcadedb_ts_doc,arcadedb_ts_native,arcadedb_ts_doc_server,arcadedb_ts_native_server
stage 12-e2 -- --lanes e2 --workloads hybrid,atomicity --scale e2 --backends arcadedb_e2,arcadedb_e2_server
stage 13-e4 -- --lanes e4 --workloads decomp --scale e2 --backends arcadedb_e4
stage 14-lifecycle-lc10k BENCH_LC_ITERS=5 BENCH_LC_WARMUP=2 -- --lanes lifecycle --scale lc10k --backends arcadedb_embedded,arcadedb_server
stage 15-l2-oltp-micro-strict -- --lanes l2 --workloads oltp --scale micro --durability strict --backends "${G2[@]}"
stage 16-l1tpc-micro-oltp-strict BENCH_TPC_SF=0.01 BENCH_TPC_DATA=/data/tpch -- --lanes l1tpc --workloads oltp --scale micro --durability strict --backends arcadedb_embedded,arcadedb_server
say ALL-DONE
