#!/usr/bin/env bash
# One claim of the text-search lane study, started by the host's Worker as `bash ./run_ab.sh` with OUT=<phase> in the environment (PREREG-textlane.md).
# Phases, in this order, one claim each: inputs, check, load, qualify, solo, plan, parallel (or par: plan, parallel and analyze), analyze.
# Environment: TX_DATA (the data root: one folder per dataset and inputs.json), TX_WORK (the study folder), TX_RUN (run name, YY.MM), HUMEM_HOST_CPUS (the solo lane's cpus,
# default 0-11), TX_MEM_GB (memory cap of one cell, default 24: two caps fit in 48 GB), TX_PROFILE (small by default), TX_BACKENDS, TX_REAL (engines that load and qualify),
# TX_DATASETS (comma list of dataset keys, default nq,cohere), TX_CONFIGS (default aligned,vendor), TX_ONLY (comma list of classes for `solo`), TX_ROUNDS (parallel: A-B),
# TX_ZIPS (`inputs` only: space-separated KEY=PATH of BEIR zips that are already on disk; nothing is downloaded here), TX_ADOPT (`inputs` only: space-separated keys of
# folders already unpacked in TX_DATA).
# `inputs`, `check`, `load`, `qualify` are untimed. The timed claims are `solo` and `parallel`, on the solo lane's cpus. Nothing here is started by hand on the mini.
set -euo pipefail
OUT=${OUT:?OUT is the phase: inputs, check, load, qualify, solo, plan, parallel, analyze or par}
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
CLI=${TX_CLI:-$HERE/tx_cli.py}
TX_DATA=${TX_DATA:?TX_DATA is the data root}
TX_WORK=${TX_WORK:?TX_WORK is the study folder}
TX_RUN=${TX_RUN:?TX_RUN is the run name, YY.MM}
CPUS=${HUMEM_HOST_CPUS:-0-11}
A=${CPUS%%-*}; Z=${CPUS##*-}; MID=$(( (A + Z) / 2 ))
BACKENDS=${TX_BACKENDS:-sqlite,duckdb,elasticsearch,arcadedb,arangodb,mongodb_search,mongodb_text,neo4j,cratedb,surrealdb,postgresql}
REAL=${TX_REAL:-sqlite,duckdb}
DATASETS=${TX_DATASETS:-nq,cohere}
CONFIGS=${TX_CONFIGS:-aligned,vendor}
PROFILE=${TX_PROFILE:-small}
cli() { uv run --no-project --with duckdb==2.0.1 python -I "$CLI" "$@"; }
COMMON=(--data-root "$TX_DATA" --work "$TX_WORK" --mem-gb "${TX_MEM_GB:-24}" --cpus "$CPUS" --profile "$PROFILE")
STUDY=(--backends "$BACKENDS" --datasets "$DATASETS" --configs "$CONFIGS" --solo-cpus "$CPUS" --slot-a "$A-$MID" --slot-b "$((MID + 1))-$Z" --run-name "$TX_RUN")
mkdir -p "$TX_WORK"
case "$OUT" in
  inputs)  ARGS=()
           for z in ${TX_ZIPS:-}; do ARGS+=(--zip "$z"); done
           for k in ${TX_ADOPT:-}; do ARGS+=(--adopt "$k"); done
           cli make-inputs --data-root "$TX_DATA" --profile "$PROFILE" "${ARGS[@]}" ;;
  check)   cli check-data "${COMMON[@]}"; cli prepare "${COMMON[@]}" ;;
  load)    for b in ${REAL//,/ }; do
             for d in ${DATASETS//,/ }; do
               for c in ${CONFIGS//,/ }; do
                 cli load "${COMMON[@]}" --backend "$b" --dataset "$d" --config "$c" --mode bulk
                 cli load "${COMMON[@]}" --backend "$b" --dataset "$d" --config "$c" --mode transactional --durability relaxed
                 cli load "${COMMON[@]}" --backend "$b" --dataset "$d" --config "$c" --mode transactional --durability strict
                 cli modes "${COMMON[@]}" --backend "$b" --dataset "$d" --config "$c"
               done
             done
           done ;;
  qualify) for b in ${REAL//,/ }; do
             for d in ${DATASETS//,/ }; do
               for c in ${CONFIGS//,/ }; do
                 cli qualify "${COMMON[@]}" --backend "$b" --dataset "$d" --config "$c"
                 cli capabilities "${COMMON[@]}" --backend "$b" --dataset "$d" --config "$c"
               done
             done
           done ;;
  solo)    cli solo "${COMMON[@]}" "${STUDY[@]}" ${TX_ONLY:+--only "$TX_ONLY"} ;;
  plan)    cli plan "${COMMON[@]}" "${STUDY[@]}" ;;
  parallel) cli parallel "${COMMON[@]}" "${STUDY[@]}" ${TX_ROUNDS:+--rounds "$TX_ROUNDS"} ;;
  analyze) cli analyze "${COMMON[@]}" "${STUDY[@]}" ;;
  par)     cli plan "${COMMON[@]}" "${STUDY[@]}"; cli parallel "${COMMON[@]}" "${STUDY[@]}"; cli analyze "${COMMON[@]}" "${STUDY[@]}" ;;
  *) echo "unknown OUT=$OUT" >&2; exit 2 ;;
esac
