#!/usr/bin/env bash
# One claim of the time-series lane study, started by the host's Worker as `bash ./run_ab.sh` with OUT=<phase> in the environment (PREREG-time-series-lane.md).
# Phases, in this order, one claim each: inputs, check, load, qualify, solo, plan, parallel (or par: plan, parallel and analyze), analyze.
# Environment: TS_DATA (the data root this study reads: load/ and inputs.json), TS_WORK (the study folder), TS_RUN (run name, YY.MM),
# HUMEM_HOST_CPUS (the solo lane's cpus, default 0-11), TS_MEM_GB (memory cap of one cell, default 24: two caps fit in 48 GB), TS_PROFILE (small by default),
# TS_BACKENDS, TS_ONLY (comma list of workloads for `solo`) TS_SCALE (hosts, `inputs` only, default 100),
# TS_TSBS_COMMIT (`inputs` only: the pinned commit of tsbs_generate_data, required when the real binary is on PATH or the data is adopted; TS_STANDIN=1 writes the stand-in instead),
# TS_ADOPT and TS_ADOPT_RECORD (`inputs` only: a data kit folder made by the real generator and its tsbs_result.json; the commit, command and SHA-256 must match, nothing is generated).
# `inputs`, `check`, `load`, `qualify` are untimed. The timed claims are `solo` and `parallel`, on the solo lane's cpus.
# Parallel pass (shared queue, humemai/mmdbbench#378): the workers follow from the cores (HUMEM_HOST_CPUS, else the affinity; worker_sets.py). QUEUE_BUDGET_GB, QUEUE_MARGIN_MB. No defaults: the pass refuses to start without them (set after humem-ops#771). QUEUE_PEAK_FALLBACK_GB (optional, `plan` only): the memory cap in GiB that a cell with no measured solo peak is queued at; QUEUE_CALIBRATION_FIRST_GB (optional, with it, `plan` only): a cell with no measured peak is first calibrated at this smaller cap in GiB so several calibration runs fit the budget at once, and again at the fallback cap if it goes over (#676); without it such a cell stays solo only.
set -euo pipefail
OUT=${OUT:?OUT is the phase: inputs, check, load, qualify, solo, plan, parallel, analyze or par}
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
HUMEMDB=$(sed -n 's/^VERSION = "\([^"]*\)".*/\1/p' "$HERE/../humemdb_pin.py")  # the one HumemDB pin
: "${HUMEMDB:?no VERSION in humemdb_pin.py}"
CLI=${TS_CLI:-$HERE/time_series_cli.py}
TS_DATA=${TS_DATA:?TS_DATA is the data root}
TS_WORK=${TS_WORK:?TS_WORK is the study folder}
TS_RUN=${TS_RUN:?TS_RUN is the run name, YY.MM}
CPUS=${HUMEM_HOST_CPUS:-0-11}
# the timed engines: the time series row of humemai/mmdbbench#788, without arcadedb_embedded_native (its wheel cannot share an environment with arcadedb-jvm, #794)
BACKENDS=${TS_BACKENDS:-arcadedb_embedded,arcadedb_server,arcadedb_server_native,arangodb,surrealdb_embedded,surrealdb_server,humemdb,sqlite,timescaledb}
# the untimed answer check (`load`, `qualify`): two independent engines that must both give the expected answers; DuckDB is only here
REAL=${TS_REAL:-sqlite,duckdb}
cli() { uv run --no-project --with duckdb==2.0.1 --with sqlean.py==3.54.1.0 --with 'psycopg[binary]==3.3.11' --with python-arango==8.3.8 --with numpy==2.5.5 --with pymongo==4.20.3 --with redis==8.2.1 --with requests==2.34.2 --with "humemdb==$HUMEMDB" --with 'surrealdb[embedded]==3.0.0' --with arcadedb-jvm==26.12.1.post1 python -I "$CLI" "$@"; }
COMMON=(--data-root "$TS_DATA" --work "$TS_WORK" --mem-gb "${TS_MEM_GB:-24}" --cpus "$CPUS" --profile "${TS_PROFILE:-small}")
STUDY=(--backends "$BACKENDS" --solo-cpus "$CPUS" ${QUEUE_BUDGET_GB:+--budget-gb "$QUEUE_BUDGET_GB"} ${QUEUE_MARGIN_MB:+--margin-mb "$QUEUE_MARGIN_MB"} --run-name "$TS_RUN")
mkdir -p "$TS_WORK"
case "$OUT" in
  inputs)  cli generate --data-root "$TS_DATA" --profile "${TS_PROFILE:-small}" --scale "${TS_SCALE:-100}" ${TS_TSBS_COMMIT:+--tsbs-commit "$TS_TSBS_COMMIT"} ${TS_STANDIN:+--standin} ${TS_ADOPT:+--adopt "$TS_ADOPT" --adopt-record "${TS_ADOPT_RECORD:?TS_ADOPT_RECORD is the tsbs_result.json of the data kit}"} ;;
  check)   cli check-data "${COMMON[@]}" --deep; cli prepare "${COMMON[@]}"; cli print-queries --work "$TS_WORK" --out "$TS_WORK/queries_sql.md" ;;
  load)    for b in ${REAL//,/ }; do cli load "${COMMON[@]}" --backend "$b"; done ;;
  qualify) for b in ${REAL//,/ }; do cli qualify "${COMMON[@]}" --backend "$b"; done ;;
  solo)    cli solo "${COMMON[@]}" "${STUDY[@]}" ${TS_ONLY:+--only "$TS_ONLY"} ;;
  plan)    cli plan "${COMMON[@]}" "${STUDY[@]}" ${QUEUE_PEAK_FALLBACK_GB:+--peak-fallback-gb "$QUEUE_PEAK_FALLBACK_GB"} ${QUEUE_CALIBRATION_FIRST_GB:+--calibration-first-gb "$QUEUE_CALIBRATION_FIRST_GB"} ;;
  parallel) cli parallel "${COMMON[@]}" "${STUDY[@]}" ;;
  analyze) cli analyze "${COMMON[@]}" "${STUDY[@]}" ;;
  par)     cli plan "${COMMON[@]}" "${STUDY[@]}" ${QUEUE_PEAK_FALLBACK_GB:+--peak-fallback-gb "$QUEUE_PEAK_FALLBACK_GB"} ${QUEUE_CALIBRATION_FIRST_GB:+--calibration-first-gb "$QUEUE_CALIBRATION_FIRST_GB"}; cli parallel "${COMMON[@]}" "${STUDY[@]}"; cli analyze "${COMMON[@]}" "${STUDY[@]}" ;;
  preflight) CLI="$HERE/../small_pass.py" cli preflight time_series "$BACKENDS" ;;  # every engine of the list has its class, packages and image: run it before the first load
  smoke)   ready=$(CLI="$HERE/../small_pass.py" cli ready time_series "$BACKENDS") && [ -n "$ready" ] && cli smoke --work "${TS_WORK}/smoke" --backends "$ready" --cpus "${SMOKE_CPUS:-0-3}" --mem-gb 2 --profile micro ;;  # the lane's own smallest scale, the engines whose image is here
  *) echo "unknown OUT=$OUT" >&2; exit 2 ;;
esac
