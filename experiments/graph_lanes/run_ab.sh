#!/usr/bin/env bash
# One claim of the graph lanes study, started by the host's Worker as `bash ./run_ab.sh` with OUT=<phase> in the environment (PREREG-graph-lanes.md).
# Phases, in this order, one claim each: inputs, check, load, qualify, solo, plan, parallel (or par: plan, parallel and analyze), analyze.
# Environment: GL_DATA (the data root this study reads: load/ and inputs.json), GL_WORK (the study folder), GL_RUN (run name, YY.MM),
# HUMEM_HOST_CPUS (the solo lane's cpus, default 0-11), GL_MEM_GB (memory cap of one cell, default 24: two caps fit in 48 GB), GL_PROFILE (small by default),
# GL_BACKENDS, GL_ONLY (comma list of cells for `solo`), GL_ROUNDS (parallel: A-B).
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
A=${CPUS%%-*}; Z=${CPUS##*-}; MID=$(( (A + Z) / 2 ))
BACKENDS=${GL_BACKENDS:-sqlite,duckdb,arangodb,arcadedb_embedded,arcadedb_server,duckdb_duckpgq,ladybugdb,memgraph,mongodb,neo4j,postgresql_age,surrealdb_embedded,surrealdb_server}
REAL=${GL_REAL:-sqlite,duckdb}
cli() { uv run --no-project --with duckdb==2.0.1 --with python-arango==8.3.8 --with ladybug==0.23.1 --with neo4j==6.4.1 --with 'psycopg[binary]==3.3.9' --with pymongo==4.20.2 --with requests --with 'surrealdb[embedded]==3.0.0' --with arcadedb-jvm==26.11.1.post4 --with numpy python -I "$CLI" "$@"; }
COMMON=(--data-root "$GL_DATA" --work "$GL_WORK" --mem-gb "${GL_MEM_GB:-24}" --cpus "$CPUS" --profile "${GL_PROFILE:-small}")
STUDY=(--backends "$BACKENDS" --solo-cpus "$CPUS" --slot-a "$A-$MID" --slot-b "$((MID + 1))-$Z" --run-name "$GL_RUN")
mkdir -p "$GL_WORK"
case "$OUT" in
  inputs)  cli make-synth --data-root "$GL_DATA" --profile "${GL_PROFILE:-small}" ;;
  check)   cli check-data "${COMMON[@]}"; cli prepare "${COMMON[@]}"; cli print-queries --out "$GL_WORK/queries_sql.md"; cli options > "$GL_WORK/analytics_options.md" ;;
  load)    for b in ${REAL//,/ }; do cli load "${COMMON[@]}" --backend "$b"; done ;;
  qualify) for b in ${REAL//,/ }; do cli qualify "${COMMON[@]}" --backend "$b"; done ;;
  solo)    cli solo "${COMMON[@]}" "${STUDY[@]}" ${GL_ONLY:+--only "$GL_ONLY"} ;;
  plan)    cli plan "${COMMON[@]}" "${STUDY[@]}" ;;
  parallel) cli parallel "${COMMON[@]}" "${STUDY[@]}" ${GL_ROUNDS:+--rounds "$GL_ROUNDS"} ;;
  analyze) cli analyze "${COMMON[@]}" "${STUDY[@]}" ;;
  par)     cli plan "${COMMON[@]}" "${STUDY[@]}"; cli parallel "${COMMON[@]}" "${STUDY[@]}"; cli analyze "${COMMON[@]}" "${STUDY[@]}" ;;
  *) echo "unknown OUT=$OUT" >&2; exit 2 ;;
esac
