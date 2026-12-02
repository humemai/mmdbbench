#!/usr/bin/env bash
# One claim of the table-lane study, started by the host's Worker as `bash ./run_ab.sh` with OUT=<phase> in the environment (PREREG.md).
# Phases: check, load, qualify, solo, then plan, parallel, analyze (or `par`, the three in one claim). Run them in this order, one claim each; each reads what the earlier ones wrote under $TL_WORK.
# Environment: TL_DATA (the dbgen folder: data/, updates/, queries-validation/, answers/), TL_WORK (the study folder), TL_RUN (run name, YY.MM),
# HUMEM_HOST_CPUS (the solo lane's cpus, default 0-11), TL_MEM_GB (memory cap of one cell, default 24: two caps fit in 48 GB),
# TABLELANES_PG_IMAGE (default: the digest pinned in tl_engines.py; `docker pull` it first).
set -euo pipefail
OUT=${OUT:?OUT is the phase: check, load, qualify, solo, plan, parallel, analyze or par}
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
CLI=${TL_CLI:-$HERE/cli.py}
TL_DATA=${TL_DATA:?TL_DATA is the dbgen output folder}
TL_WORK=${TL_WORK:?TL_WORK is the study folder}
TL_RUN=${TL_RUN:?TL_RUN is the run name, YY.MM}
CPUS=${HUMEM_HOST_CPUS:-0-11}
A=${CPUS%%-*}; Z=${CPUS##*-}; MID=$(( (A + Z) / 2 ))
BACKENDS=${TL_BACKENDS:-sqlite,duckdb,postgresql,arcadedb_embedded}
cli() { uv run --no-project --with duckdb==2.0.1 --with arcadedb-jvm==26.11.1 --with 'psycopg[binary]==3.3.9' python -I "$CLI" "$@"; }
COMMON=(--data-root "$TL_DATA" --work "$TL_WORK" --mem-gb "${TL_MEM_GB:-24}" --cpus "$CPUS")
STUDY=(--backends "$BACKENDS" --solo-cpus "$CPUS" --slot-a "$A-$MID" --slot-b "$((MID + 1))-$Z" --run-name "$TL_RUN")
mkdir -p "$TL_WORK"
case "$OUT" in
  check)   cli check-data "${COMMON[@]}"; cli prepare "${COMMON[@]}" ;;
  load)    for b in ${BACKENDS//,/ }; do cli load "${COMMON[@]}" --backend "$b"; done ;;
  qualify) for b in ${BACKENDS//,/ }; do cli qualify "${COMMON[@]}" --backend "$b"; done ;;
  solo)    cli solo "${COMMON[@]}" "${STUDY[@]}" ;;
  plan)    cli plan "${COMMON[@]}" "${STUDY[@]}" ;;
  parallel) cli parallel "${COMMON[@]}" "${STUDY[@]}" ;;
  analyze) cli analyze "${COMMON[@]}" "${STUDY[@]}" ;;
  par)     cli plan "${COMMON[@]}" "${STUDY[@]}"; cli parallel "${COMMON[@]}" "${STUDY[@]}"; cli analyze "${COMMON[@]}" "${STUDY[@]}" ;;
  *) echo "unknown OUT=$OUT" >&2; exit 2 ;;
esac
