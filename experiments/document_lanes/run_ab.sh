#!/usr/bin/env bash
# One claim of the document-lane study, started by the host's Worker as `bash ./run_ab.sh` with OUT=<phase> in the environment (PREREG-document-lanes.md).
# Phases, in this order, one claim each: inputs, check, load, qualify, solo, plan, parallel (or par: plan, parallel and analyze), analyze.
# Environment: DL_KIT (the sampling kit's openalex-works folder: small/, pool/, pool_ids.tsv.gz; `inputs` only), DL_DATA (the data root this study reads: load/, insert/, inputs.json),
# DL_WORK (the study folder), DL_RUN (run name, YY.MM), HUMEM_HOST_CPUS (the solo lane's cpus, default 0-11), DL_MEM_GB (memory cap of one cell, default 24: two caps fit in 48 GB),
# DL_PROFILE (small by default), DL_BACKENDS, DL_ONLY (comma list of workloads for `solo`) DL_K (works in the small size, default 500000).
# Every write cell runs in the class `bounded`; `solo` also runs the check cell D02@strict (n=3), which the parallel phases leave out.
# `inputs`, `check`, `load`, `qualify` are untimed. The timed claims are `solo` and `parallel`, on the solo lane's cpus.
# Parallel pass (shared queue, humemai/mmdbbench#378): the workers follow from the cores (HUMEM_HOST_CPUS, else the affinity; worker_sets.py). QUEUE_BUDGET_GB, QUEUE_MARGIN_MB. No defaults: the pass refuses to start without them (set after humem-ops#771). QUEUE_PEAK_FALLBACK_GB (optional, `plan` only): the memory cap in GiB that a cell with no measured solo peak is queued at; QUEUE_CALIBRATION_FIRST_GB (optional, with it, `plan` only): a cell with no measured peak is first calibrated at this smaller cap in GiB so several calibration runs fit the budget at once, and again at the fallback cap if it goes over (#676); without it such a cell stays solo only.
set -euo pipefail
OUT=${OUT:?OUT is the phase: inputs, check, load, qualify, solo, plan, parallel, analyze or par}
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
HUMEMDB=$(sed -n 's/^VERSION = "\([^"]*\)".*/\1/p' "$HERE/../humemdb_pin.py")  # the one HumemDB pin
: "${HUMEMDB:?no VERSION in humemdb_pin.py}"
CLI=${DL_CLI:-$HERE/document_cli.py}
DL_DATA=${DL_DATA:?DL_DATA is the data root}
DL_WORK=${DL_WORK:?DL_WORK is the study folder}
DL_RUN=${DL_RUN:?DL_RUN is the run name, YY.MM}
CPUS=${HUMEM_HOST_CPUS:-0-11}
BACKENDS=${DL_BACKENDS:-arcadedb_embedded,arcadedb_server,arcadedb_server_native,arangodb,surrealdb_embedded,surrealdb,humemdb,sqlite,mongodb,postgresql}
REAL=${DL_REAL:-$BACKENDS}  # the databases that run are the ones that are loaded and qualified (humemai/mmdbbench#880)
cli() { uv run --no-project --python 3.12 --with "humemdb==$HUMEMDB" --with duckdb==2.0.1 --with sqlean.py==3.54.1.0 --with arcadedb-jvm==26.12.1.post1 --with 'psycopg[binary]==3.3.11' --with python-arango==8.3.8 --with 'surrealdb[embedded]==3.0.0' --with pymongo==4.20.3 --with elasticsearch==9.6.2 python -I "$CLI" "$@"; }
COMMON=(--data-root "$DL_DATA" --work "$DL_WORK" --mem-gb "${DL_MEM_GB:-24}" --cpus "$CPUS" --profile "${DL_PROFILE:-small}")
STUDY=(--backends "$BACKENDS" --solo-cpus "$CPUS" ${QUEUE_BUDGET_GB:+--budget-gb "$QUEUE_BUDGET_GB"} ${QUEUE_MARGIN_MB:+--margin-mb "$QUEUE_MARGIN_MB"} --run-name "$DL_RUN")
mkdir -p "$DL_WORK"
case "$OUT" in
  inputs)  KIT=${DL_KIT:?DL_KIT is the sampling kit folder}
           cli make-inputs --data-root "$DL_DATA" --small "$KIT/small" --pool "$KIT/pool" --ids "$KIT/pool_ids.tsv.gz" --k "${DL_K:-500000}" ;;
  check)   cli check-data "${COMMON[@]}"; cli prepare "${COMMON[@]}" ;;
  load)    for b in ${REAL//,/ }; do cli load "${COMMON[@]}" --backend "$b"; done ;;
  qualify) for b in ${REAL//,/ }; do cli qualify "${COMMON[@]}" --backend "$b"; cli capabilities "${COMMON[@]}" --backend "$b"; done ;;
  solo)    cli solo "${COMMON[@]}" "${STUDY[@]}" ${DL_ONLY:+--only "$DL_ONLY"} ;;
  plan)    cli plan "${COMMON[@]}" "${STUDY[@]}" ${QUEUE_PEAK_FALLBACK_GB:+--peak-fallback-gb "$QUEUE_PEAK_FALLBACK_GB"} ${QUEUE_CALIBRATION_FIRST_GB:+--calibration-first-gb "$QUEUE_CALIBRATION_FIRST_GB"} ;;
  parallel) cli parallel "${COMMON[@]}" "${STUDY[@]}" ;;
  analyze) cli analyze "${COMMON[@]}" "${STUDY[@]}" ;;
  par)     cli plan "${COMMON[@]}" "${STUDY[@]}" ${QUEUE_PEAK_FALLBACK_GB:+--peak-fallback-gb "$QUEUE_PEAK_FALLBACK_GB"} ${QUEUE_CALIBRATION_FIRST_GB:+--calibration-first-gb "$QUEUE_CALIBRATION_FIRST_GB"}; cli parallel "${COMMON[@]}" "${STUDY[@]}"; cli analyze "${COMMON[@]}" "${STUDY[@]}" ;;
  preflight) CLI="$HERE/../small_pass.py" cli preflight document "$BACKENDS" ;;  # every engine of the list has its class, packages and image: run it before the first load
  smoke)   ready=$(CLI="$HERE/../small_pass.py" cli ready document "$BACKENDS") && [ -n "$ready" ] && cli smoke --work "${DL_WORK}/smoke" --backends "$ready" --cpus "${SMOKE_CPUS:-0-3}" --mem-gb 2 --profile micro ;;  # the lane's own smallest scale, the engines whose image is here
  *) echo "unknown OUT=$OUT" >&2; exit 2 ;;
esac
