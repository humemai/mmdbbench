#!/usr/bin/env bash
# One claim of the text-search lane study, started by the host's Worker as `bash ./run_ab.sh` with OUT=<phase> in the environment (PREREG-text-search-lane.md).
# Phases, in this order, one claim each: inputs, check, load, qualify, sample-check (once, untimed), t02-apart (a diagnostic, only when T02 is over its limit), solo, plan, parallel (or par: plan, parallel and analyze), analyze.
# Environment: TX_DATA (the data root: one folder per dataset and inputs.json), TX_WORK (the study folder), TX_RUN (run name, YY.MM), HUMEM_HOST_CPUS (the solo lane's cpus,
# default 0-11), TX_MEM_GB (memory cap of one cell, default 24: two caps fit in 48 GB), TX_PROFILE (small by default), TX_BACKENDS, TX_REAL (engines that load and qualify),
# TX_DATASETS (comma list of dataset keys, default nq,cohere), TX_CONFIGS (default aligned,vendor), TX_ONLY (comma list of classes for `solo`)
# TX_ZIPS (`inputs` only: space-separated KEY=PATH of BEIR zips that are already on disk; nothing is downloaded here), TX_ADOPT (`inputs` only: space-separated keys of
# folders already unpacked in TX_DATA).
# `inputs`, `check`, `load`, `qualify` are untimed. The timed claims are `solo` and `parallel`, on the solo lane's cpus. Nothing here is started by hand on the mini.
# Parallel pass (shared queue, humemai/mmdbbench#378): the workers follow from the cores (HUMEM_HOST_CPUS, else the affinity; worker_sets.py). QUEUE_BUDGET_GB, QUEUE_MARGIN_MB. No defaults: the pass refuses to start without them (set after humem-ops#771). QUEUE_PEAK_FALLBACK_GB (optional, `plan` only): the memory cap in GiB that a cell with no measured solo peak is queued at; QUEUE_CALIBRATION_FIRST_GB (optional, with it, `plan` only): a cell with no measured peak is first calibrated at this smaller cap in GiB so several calibration runs fit the budget at once, and again at the fallback cap if it goes over (#676); without it such a cell stays solo only.
set -euo pipefail
OUT=${OUT:?OUT is the phase: inputs, check, load, qualify, sample-check, t02-apart, solo, plan, parallel, analyze or par}
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
HUMEMDB=$(sed -n 's/^VERSION = "\([^"]*\)".*/\1/p' "$HERE/../humemdb_pin.py")  # the one HumemDB pin
: "${HUMEMDB:?no VERSION in humemdb_pin.py}"
CLI=${TX_CLI:-$HERE/text_search_cli.py}
TX_DATA=${TX_DATA:?TX_DATA is the data root}
TX_WORK=${TX_WORK:?TX_WORK is the study folder}
TX_RUN=${TX_RUN:?TX_RUN is the run name, YY.MM}
CPUS=${HUMEM_HOST_CPUS:-0-11}
BACKENDS=${TX_BACKENDS:-arcadedb_embedded,arcadedb_server,arcadedb_server_native,arangodb,surrealdb_embedded,surrealdb,humemdb,sqlite,elasticsearch}
REAL=${TX_REAL:-sqlite}
DATASETS=${TX_DATASETS:-nq,cohere}
CONFIGS=${TX_CONFIGS:-aligned,vendor}
PROFILE=${TX_PROFILE:-small}
cli() { uv run --no-project --with duckdb==2.0.1 --with sqlean.py==3.54.1.0 --with 'psycopg[binary]==3.3.11' --with elasticsearch==9.6.2 --with 'surrealdb[embedded]==3.0.0' --with neo4j==6.4.1 --with python-arango==8.3.8 --with pymongo==4.20.3 --with "humemdb==$HUMEMDB" --with numpy==2.5.5 --with arcadedb-jvm==26.12.1.post1 python -I "$CLI" "$@"; }
COMMON=(--data-root "$TX_DATA" --work "$TX_WORK" --mem-gb "${TX_MEM_GB:-24}" --cpus "$CPUS" --profile "$PROFILE")
STUDY=(--backends "$BACKENDS" --datasets "$DATASETS" --configs "$CONFIGS" --solo-cpus "$CPUS" ${QUEUE_BUDGET_GB:+--budget-gb "$QUEUE_BUDGET_GB"} ${QUEUE_MARGIN_MB:+--margin-mb "$QUEUE_MARGIN_MB"} --run-name "$TX_RUN")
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
                 cli load "${COMMON[@]}" --backend "$b" --dataset "$d" --config "$c"
                 if [ "$d" = nq ]; then cli load "${COMMON[@]}" --backend "$b" --dataset "$d" --config "$c" --vectors; fi  # the hybrid store (T08), apart from the NQ store: its own limit and its own outcome
               done
             done
           done ;;
  qualify) for b in ${REAL//,/ }; do
             for d in ${DATASETS//,/ }; do
               for c in ${CONFIGS//,/ }; do
                 cli qualify "${COMMON[@]}" --backend "$b" --dataset "$d" --config "$c"
                 cli capabilities "${COMMON[@]}" --backend "$b" --dataset "$d" --config "$c"
                 cli durability "${COMMON[@]}" --backend "$b" --dataset "$d" --config "$c"
               done
             done
           done ;;
  sample-check) cli sample-check "${COMMON[@]}" --backend sqlite --config aligned --dataset nq ;;  # once, untimed, after `qualify` of SQLite: the sample's scores beside those of every judged question (#857)
  t02-apart) [ -n "${T02_BACKEND:-}" ] || { echo "OUT=t02-apart needs T02_BACKEND, the engine whose store \`load\` made (for example T02_BACKEND=arcadedb_embedded)" >&2; exit 2; }
             cli t02-apart "${COMMON[@]}" --backend "$T02_BACKEND" --config aligned --dataset nq --questions "${T02_QUESTIONS:-5}" ;;  # after `load`: the top k and the count of all matches apart (#794)
  solo)    cli solo "${COMMON[@]}" "${STUDY[@]}" ${TX_ONLY:+--only "$TX_ONLY"} ;;
  plan)    cli plan "${COMMON[@]}" "${STUDY[@]}" ${QUEUE_PEAK_FALLBACK_GB:+--peak-fallback-gb "$QUEUE_PEAK_FALLBACK_GB"} ${QUEUE_CALIBRATION_FIRST_GB:+--calibration-first-gb "$QUEUE_CALIBRATION_FIRST_GB"} ;;
  parallel) cli parallel "${COMMON[@]}" "${STUDY[@]}" ;;
  analyze) cli analyze "${COMMON[@]}" "${STUDY[@]}" ;;
  par)     cli plan "${COMMON[@]}" "${STUDY[@]}" ${QUEUE_PEAK_FALLBACK_GB:+--peak-fallback-gb "$QUEUE_PEAK_FALLBACK_GB"} ${QUEUE_CALIBRATION_FIRST_GB:+--calibration-first-gb "$QUEUE_CALIBRATION_FIRST_GB"}; cli parallel "${COMMON[@]}" "${STUDY[@]}"; cli analyze "${COMMON[@]}" "${STUDY[@]}" ;;
  preflight) CLI="$HERE/../small_pass.py" cli preflight text_search "$BACKENDS" ;;  # every engine of the list has its class, packages and image: run it before the first load
  smoke)   ready=$(CLI="$HERE/../small_pass.py" cli ready text_search "$BACKENDS") && [ -n "$ready" ] && cli smoke --work "${TX_WORK}/smoke" --backends "$ready" --cpus "${SMOKE_CPUS:-0-3}" --mem-gb 2 ;;  # the lane's own smallest scale, the engines whose image is here
  *) echo "unknown OUT=$OUT" >&2; exit 2 ;;
esac
