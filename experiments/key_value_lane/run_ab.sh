#!/usr/bin/env bash
# One claim of the key-value lane study, started by the host's Worker as `bash ./run_ab.sh` with OUT=<phase> in the environment (PREREG-key-value-lane.md).
# Phases, in this order, one claim each: inputs, check, load, qualify, solo, plan, parallel (or par: plan, parallel and analyze), analyze.
# Environment: KV_DATA (the data root: traces/ and inputs.json), KV_WORK (the study folder), KV_RUN (run name, YY.MM), HUMEM_HOST_CPUS (the solo lane's cpus, default 0-11),
# KV_MEM_GB (memory cap of one cell, default 24: two caps fit in 48 GB), KV_PROFILE (small by default; `inputs` only), KV_BACKENDS, KV_REAL (engines that load and qualify),
# KV_CLIENTS (comma list of client counts, default 1,8), KV_WORKLOADS (comma list of workload letters of the cells, default A,B,C,D,E,F), KV_ONLY (comma list of workload letters for `solo`)
# KV_CLIENT_MODE (processes, the registered mode and the default; threads is an opt-in that is not used for registered numbers).
# `inputs`, `check`, `load`, `qualify` are untimed. The timed claims are `solo` and `parallel`, on the solo lane's cpus. Nothing here is started by hand on the mini.
# Parallel pass (shared queue, humemai/mmdbbench#378): the workers follow from the cores (HUMEM_HOST_CPUS, else the affinity; worker_sets.py). QUEUE_BUDGET_GB, QUEUE_MARGIN_MB. No defaults: the pass refuses to start without them (set after humem-ops#771). QUEUE_PEAK_FALLBACK_GB (optional, `plan` only): the memory cap in GiB that a cell with no measured solo peak is queued at; QUEUE_CALIBRATION_FIRST_GB (optional, with it, `plan` only): a cell with no measured peak is first calibrated at this smaller cap in GiB so several calibration runs fit the budget at once, and again at the fallback cap if it goes over (#676); without it such a cell stays solo only.
set -euo pipefail
OUT=${OUT:?OUT is the phase: inputs, check, load, qualify, solo, plan, parallel, analyze or par}
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
HUMEMDB=$(sed -n 's/^VERSION = "\([^"]*\)".*/\1/p' "$HERE/../humemdb_pin.py")  # the one HumemDB pin
: "${HUMEMDB:?no VERSION in humemdb_pin.py}"
CLI=${KV_CLI:-$HERE/key_value_cli.py}
KV_DATA=${KV_DATA:?KV_DATA is the data root}
KV_WORK=${KV_WORK:?KV_WORK is the study folder}
KV_RUN=${KV_RUN:?KV_RUN is the run name, YY.MM}
CPUS=${HUMEM_HOST_CPUS:-0-11}
BACKENDS=${KV_BACKENDS:-arcadedb_jvm,arcadedb,arcadedb_server,arcadedb_server_native,arangodb,surrealdb_embedded,surrealdb,humemdb,sqlite,redis}
REAL=${KV_REAL:-sqlite,humemdb,redis,arcadedb,arcadedb_jvm,arcadedb_server}
# The timed design (amendments of 2026-12-18, #788, and 2026-12-25, #993): workloads A to F at 1 and 8 clients. KV_WORKLOADS and KV_CLIENTS name any other set.
CLIENTS=${KV_CLIENTS:-1,8}
WORKLOADS=${KV_WORKLOADS:-${KV_ONLY:-A,B,C,D,E,F}}
# ArcadeDB: `arcadedb` (native) and `arcadedb-jvm` share the import name, so one environment holds one of them: KV_ARCADE_PACKAGE names it, and the other row set runs in a pass of its own
cli() { uv run --no-project --with duckdb==2.0.1 --with sqlean.py==3.54.1.0 --with redis==8.2.1 --with "humemdb==$HUMEMDB" --with requests==2.34.2 --with "${KV_ARCADE_PACKAGE:-arcadedb==26.12.1.post1}" --with 'psycopg[binary]==3.3.11' --with pymongo==4.20.3 --with python-arango==8.3.8 --with crate==2.4.0 --with 'surrealdb[embedded]==3.0.0' python -I "$CLI" "$@"; }
COMMON=(--data-root "$KV_DATA" --work "$KV_WORK" --mem-gb "${KV_MEM_GB:-24}" --cpus "$CPUS" --clients "$CLIENTS" --workloads "$WORKLOADS")
STUDY=(--backends "$BACKENDS" --solo-cpus "$CPUS" ${QUEUE_BUDGET_GB:+--budget-gb "$QUEUE_BUDGET_GB"} ${QUEUE_MARGIN_MB:+--margin-mb "$QUEUE_MARGIN_MB"} --run-name "$KV_RUN")
mkdir -p "$KV_WORK"
case "$OUT" in
  inputs)  cli make-inputs --data-root "$KV_DATA" --profile "${KV_PROFILE:-small}" ;;
  check)   cli check-data "${COMMON[@]}"; cli prepare "${COMMON[@]}" ;;
  load)    for b in ${REAL//,/ }; do
             cli load "${COMMON[@]}" --backend "$b"
             cli integrity "${COMMON[@]}" --backend "$b"
           done ;;
  qualify) for b in ${REAL//,/ }; do cli qualify "${COMMON[@]}" --backend "$b"; done ;;
  solo)    cli solo "${COMMON[@]}" "${STUDY[@]}" ${KV_ONLY:+--only "$KV_ONLY"} ;;
  plan)    cli plan "${COMMON[@]}" "${STUDY[@]}" ${QUEUE_PEAK_FALLBACK_GB:+--peak-fallback-gb "$QUEUE_PEAK_FALLBACK_GB"} ${QUEUE_CALIBRATION_FIRST_GB:+--calibration-first-gb "$QUEUE_CALIBRATION_FIRST_GB"} ;;
  parallel) cli parallel "${COMMON[@]}" "${STUDY[@]}" ;;
  analyze) cli analyze "${COMMON[@]}" "${STUDY[@]}" ;;
  par)     cli plan "${COMMON[@]}" "${STUDY[@]}" ${QUEUE_PEAK_FALLBACK_GB:+--peak-fallback-gb "$QUEUE_PEAK_FALLBACK_GB"} ${QUEUE_CALIBRATION_FIRST_GB:+--calibration-first-gb "$QUEUE_CALIBRATION_FIRST_GB"}; cli parallel "${COMMON[@]}" "${STUDY[@]}"; cli analyze "${COMMON[@]}" "${STUDY[@]}" ;;
  preflight) CLI="$HERE/../small_pass.py" cli preflight key_value "$BACKENDS" ;;  # every engine of the list has its class, packages and image: run it before the first load
  smoke)   ready=$(CLI="$HERE/../small_pass.py" cli ready key_value "$BACKENDS") && [ -n "$ready" ] && cli smoke --work "${KV_WORK}/smoke" --backends "$ready" --cpus "${SMOKE_CPUS:-0-3}" --mem-gb 2 --profile micro ;;  # the lane's own smallest scale, the engines whose image is here
  *) echo "unknown OUT=$OUT" >&2; exit 2 ;;
esac
