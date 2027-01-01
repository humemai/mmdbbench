#!/usr/bin/env bash
# One claim of the graph lanes study, started by the host's Worker as `bash ./run_ab.sh` with OUT=<phase> in the environment (PREREG-graph-lanes.md).
# Phases, in this order, one claim each: inputs, check, load, qualify, solo, plan, parallel (or par: plan, parallel and analyze), analyze.
# Environment: GL_DATA (the data root this study reads: load/ and inputs.json), GL_WORK (the study folder), GL_RUN (run name, YY.MM),
# HUMEM_HOST_CPUS (the solo lane's cpus, default 0-11), GL_MEM_GB (memory cap of one cell, default 24: two caps fit in 48 GB), GL_PROFILE (small by default),
# GL_SUITE=snb (off by default): the same for LDBC SNB Interactive v1 (real files: `graph_cli.py make-snb`).
# GL_SUITE=snb_bi (off by default): the same for LDBC SNB BI (real files: `graph_cli.py make-snb-bi`).
# GL_SUITE=lsqb (off by default): `inputs` writes LSQB's stand-in instead, and every later phase runs the nine LSQB cells on it; give it its own GL_DATA and GL_WORK (real files: `graph_cli.py make-lsqb`).
# GL_BACKENDS, GL_ONLY (comma list of cells for `solo`), Parallel pass (shared queue, humemai/mmdbbench#378): the workers follow from the cores (HUMEM_HOST_CPUS, else the affinity; worker_sets.py). QUEUE_BUDGET_GB, QUEUE_MARGIN_MB, no defaults (the pass refuses to start without them); QUEUE_PEAK_FALLBACK_GB (optional, `plan` only). QUEUE_CALIBRATION_FIRST_GB (optional, with it, `plan` only): a cell with no measured peak is first calibrated at this smaller cap in GiB so several calibration runs fit the budget at once, and again at the fallback cap if it goes over (#676).
# `inputs` writes the STAND-IN data root (the loader of the pinned LDBC files is the next step of the lane, #330): a study on it is never a result.
# `inputs`, `check`, `load`, `qualify` are untimed. The timed claims are `solo` and `parallel`, on the solo lane's cpus.
set -euo pipefail
OUT=${OUT:?OUT is the phase: inputs, check, load, qualify, solo, plan, parallel, analyze or par}
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
CLI=${GL_CLI:-$HERE/graph_cli.py}
GL_DATA=${GL_DATA:?GL_DATA is the data root}
GL_WORK=${GL_WORK:?GL_WORK is the study folder}
GL_RUN=${GL_RUN:?GL_RUN is the run name, YY.MM}
CPUS=${HUMEM_HOST_CPUS:-0-11}
BACKENDS=${GL_BACKENDS:-arcadedb_embedded,arcadedb_server,arcadedb_server_native,arcadedb_embedded_nogav,arcadedb_server_nogav,arcadedb_server_native_nogav,arangodb,surrealdb_embedded,surrealdb_server,humemdb,humemdb_server,neo4j,ladybugdb}
REAL=${GL_REAL:-sqlite}
. "$HERE/../humemdb.env"  # HUMEMDB_VERSION
# the SNB suites keep their own release (humemai/mmdbbench#1301): `inputs` and `smoke` generate the data of GL_SUITE, every other phase runs the suite its data root names
case "$OUT" in inputs | smoke) pin_of=("${GL_SUITE:-lanes}" "") ;; *) pin_of=("" "$GL_DATA") ;; esac
HUMEMDB_VERSION=$(uv run --no-project python -I "$HERE/../humemdb_pin.py" "${pin_of[@]}")
cli() { uv run --no-project --with "humemdb==$HUMEMDB_VERSION" --with duckdb==2.0.1 --with sqlean.py==3.55.0 --with python-arango==8.4.0 --with ladybug==0.24.1 --with neo4j==6.4.1 --with 'psycopg[binary]==3.3.11' --with pymongo==4.20.3 --with requests==2.34.2 --with 'surrealdb[embedded]==3.0.0' --with arcadedb-jvm==26.12.1.post1 --with numpy==2.6.0 python -I "$CLI" "$@"; }
COMMON=(--data-root "$GL_DATA" --work "$GL_WORK" --mem-gb "${GL_MEM_GB:-24}" --cpus "$CPUS" --profile "${GL_PROFILE:-small}")
STUDY=(--backends "$BACKENDS" --solo-cpus "$CPUS" ${QUEUE_BUDGET_GB:+--budget-gb "$QUEUE_BUDGET_GB"} ${QUEUE_MARGIN_MB:+--margin-mb "$QUEUE_MARGIN_MB"} --run-name "$GL_RUN")
mkdir -p "$GL_WORK"
case "$OUT" in
  inputs)  cli make-synth --data-root "$GL_DATA" --profile "${GL_PROFILE:-small}" --suite "${GL_SUITE:-lanes}" ;;
  check)   cli check-data "${COMMON[@]}"; cli prepare "${COMMON[@]}"; cli print-queries --data-root "$GL_DATA" --out "$GL_WORK/queries_sql.md"; cli options > "$GL_WORK/analytics_options.md" ;;
  load)    for b in ${REAL//,/ }; do cli load "${COMMON[@]}" --backend "$b"; done ;;
  qualify) for b in ${REAL//,/ }; do cli qualify "${COMMON[@]}" --backend "$b"; done ;;
  solo)    cli solo "${COMMON[@]}" "${STUDY[@]}" ${GL_ONLY:+--only "$GL_ONLY"} ;;
  plan)    cli plan "${COMMON[@]}" "${STUDY[@]}" ${QUEUE_PEAK_FALLBACK_GB:+--peak-fallback-gb "$QUEUE_PEAK_FALLBACK_GB"} ${QUEUE_CALIBRATION_FIRST_GB:+--calibration-first-gb "$QUEUE_CALIBRATION_FIRST_GB"} ;;
  parallel) cli parallel "${COMMON[@]}" "${STUDY[@]}" ;;
  analyze) cli analyze "${COMMON[@]}" "${STUDY[@]}" ;;
  par)     cli plan "${COMMON[@]}" "${STUDY[@]}" ${QUEUE_PEAK_FALLBACK_GB:+--peak-fallback-gb "$QUEUE_PEAK_FALLBACK_GB"} ${QUEUE_CALIBRATION_FIRST_GB:+--calibration-first-gb "$QUEUE_CALIBRATION_FIRST_GB"}; cli parallel "${COMMON[@]}" "${STUDY[@]}"; cli analyze "${COMMON[@]}" "${STUDY[@]}" ;;
  preflight) CLI="$HERE/../small_pass.py" cli preflight graph "$BACKENDS" ;;  # every engine of the list has its class, packages and image: run it before the first load
  smoke)   ready=$(CLI="$HERE/../small_pass.py" cli ready graph "$BACKENDS") && [ -n "$ready" ] && cli smoke --work "${GL_WORK}/smoke" --backends "$ready" --suite "${GL_SUITE:-lanes}" --cpus "${SMOKE_CPUS:-0-3}" --mem-gb 2 --profile micro ;;  # the lane's own smallest scale, the engines whose image is here
  *) echo "unknown OUT=$OUT" >&2; exit 2 ;;
esac
