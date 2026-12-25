#!/usr/bin/env bash
# One claim of the cross-model lane study, started by the host's Worker as `bash ./run_ab.sh` with OUT=<phase> in the environment (PREREG-cross-model-lane.md).
# Phases, in this order, one claim each: inputs, check, load, qualify, solo, plan, parallel (or par: plan, parallel and analyze), analyze.
# Environment: CM_DATA (the data root this study reads: load/ and inputs.json), CM_WORK (the study folder), CM_RUN (run name, YY.MM),
# HUMEM_HOST_CPUS (the solo lane's cpus, default 0-11), CM_MEM_GB (memory cap of one cell, default 24: two caps fit in 48 GB), CM_BACKENDS, CM_REAL (engines that load and qualify),
# CM_ONLY (comma list of operations for `solo`), CM_PROFILE (`inputs` only: smoke, micro or small), CM_SOURCES (`inputs` with small: the folder of the public source files, see cross_model_real.py).
# `inputs`, `check`, `load`, `qualify` are untimed. The timed claims are `solo` and `parallel`, on the solo lane's cpus. Nothing here is started by hand on the mini.
# Parallel pass (shared queue, humemai/mmdbbench#378): the workers follow from the cores (HUMEM_HOST_CPUS, else the affinity; worker_sets.py). QUEUE_BUDGET_GB, QUEUE_MARGIN_MB. No defaults: the pass refuses to start without them (set after humem-ops#771).
set -euo pipefail
OUT=${OUT:?OUT is the phase: inputs, check, load, qualify, solo, plan, parallel, analyze or par}
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
HUMEMDB=$(sed -n 's/^VERSION = "\([^"]*\)".*/\1/p' "$HERE/../humemdb_pin.py")  # the one HumemDB pin
: "${HUMEMDB:?no VERSION in humemdb_pin.py}"
CLI=${CM_CLI:-$HERE/cross_model_cli.py}
CM_DATA=${CM_DATA:?CM_DATA is the data root}
CM_WORK=${CM_WORK:?CM_WORK is the study folder}
CM_RUN=${CM_RUN:?CM_RUN is the run name, YY.MM}
CPUS=${HUMEM_HOST_CPUS:-0-11}
BACKENDS=${CM_BACKENDS:-arcadedb_embedded,arcadedb_server,arcadedb_server_native,arangodb,surrealdb_embedded,surrealdb_server,humemdb,postgresql,composed_qdrant_neo4j_sqlite}
REAL=${CM_REAL:-sqlite}
cli() { uv run --no-project --with "humemdb==$HUMEMDB" --with duckdb==2.0.1 --with sqlean.py==3.54.1.0 --with python-arango==8.3.8 --with ladybug==0.24.0 --with neo4j==6.4.1 --with 'psycopg[binary]==3.3.11' --with pyarrow==27.0.0 --with pymongo==4.20.3 --with requests==2.34.2 --with 'surrealdb[embedded]==3.0.0' --with qdrant-client==1.21.0 --with arcadedb-jvm==26.12.1.post1 --with numpy==2.5.5 python -I "$CLI" "$@"; }
COMMON=(--data-root "$CM_DATA" --work "$CM_WORK" --mem-gb "${CM_MEM_GB:-24}" --cpus "$CPUS")
STUDY=(--backends "$BACKENDS" --solo-cpus "$CPUS" ${QUEUE_BUDGET_GB:+--budget-gb "$QUEUE_BUDGET_GB"} ${QUEUE_MARGIN_MB:+--margin-mb "$QUEUE_MARGIN_MB"} --run-name "$CM_RUN")
mkdir -p "$CM_WORK"
case "$OUT" in
  inputs)  if [ "${CM_PROFILE:-smoke}" = small ]; then cli generate --data-root "$CM_DATA" --profile small --sources "${CM_SOURCES:?CM_SOURCES is the folder of the public source files}"; else cli generate --data-root "$CM_DATA" --profile "${CM_PROFILE:-smoke}" --standin; fi ;;
  check)   cli check-data "${COMMON[@]}" --deep; cli prepare "${COMMON[@]}" ;;
  load)    for b in ${REAL//,/ }; do cli load "${COMMON[@]}" --backend "$b"; done ;;
  qualify) for b in ${REAL//,/ }; do cli qualify "${COMMON[@]}" --backend "$b"; done ;;
  solo)    cli solo "${COMMON[@]}" "${STUDY[@]}" ${CM_ONLY:+--only "$CM_ONLY"} ;;
  plan)    cli plan "${COMMON[@]}" "${STUDY[@]}" ;;
  parallel) cli parallel "${COMMON[@]}" "${STUDY[@]}" ;;
  analyze) cli analyze "${COMMON[@]}" "${STUDY[@]}" ;;
  par)     cli plan "${COMMON[@]}" "${STUDY[@]}"; cli parallel "${COMMON[@]}" "${STUDY[@]}"; cli analyze "${COMMON[@]}" "${STUDY[@]}" ;;
  *) echo "unknown OUT=$OUT" >&2; exit 2 ;;
esac
