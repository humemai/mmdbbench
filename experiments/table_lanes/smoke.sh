#!/usr/bin/env bash
# Smoke of every step at the smallest scale (SF 0.01, seconds). It is not a study: the rows it writes are never published.
# usage: smoke.sh WORKDIR DBGEN_DIR   (env: CPUS, BACKENDS, MEM_GB)
# Parallel pass (shared queue, humemai/mmdbbench#378): QUEUE_WORKERS (equal pinned cpusets separated by '/', e.g. 0-3/4-7), QUEUE_BUDGET_GB, QUEUE_MARGIN_MB. No defaults: the pass refuses to start without them (set after humem-ops#771).
set -euo pipefail
W=${1:?work dir}; D=${2:?built dbgen dir of the TPC-H kit}
CPUS=${CPUS:-12-15}; BACKENDS=${BACKENDS:-sqlite,duckdb,postgresql,arcadedb_embedded}; MEM_GB=${MEM_GB:-6}
HERE=$(cd "$(dirname "$0")" && pwd)
PKGS=(--with duckdb==2.0.1 --with arcadedb-jvm==26.12.1.post1 --with 'psycopg[binary]==3.3.10')
cli() { nice -n 19 taskset -c "$CPUS" uv run ${UV_FLAGS:-} --no-project "${PKGS[@]}" python -I "$HERE/table_cli.py" "$@"; }
DATA=$W/tpch-smoke
COMMON=(--data-root "$DATA" --work "$W/study" --manifest "$DATA/inputs.json" --mem-gb "$MEM_GB" --cpus "$CPUS")
STUDY=(--backends "$BACKENDS" --solo-cpus "$CPUS" ${QUEUE_WORKERS:+--workers "$QUEUE_WORKERS"} ${QUEUE_BUDGET_GB:+--budget-gb "$QUEUE_BUDGET_GB"} ${QUEUE_MARGIN_MB:+--margin-mb "$QUEUE_MARGIN_MB"} --nice 19 --allow-foreign --gate-wait-s 1 --run-name smoke)
ONLY=${ONLY:-q01,q03,q06,q15,point_read,update,read_modify_write,tpch_rf1}   # read_modify_write also runs the strict check cell
mkdir -p "$W/study"
cli smoke-data "${COMMON[@]}" --dbgen-dir "$D"
cli check-data "${COMMON[@]}"
cli prepare "${COMMON[@]}"
ALL=$(printf '%s\n' duckdb ${BACKENDS//,/ } | awk '!seen[$0]++')   # DuckDB first: at this scale its answers are the reference
for b in $ALL; do cli load "${COMMON[@]}" --backend "$b"; done
for b in $ALL; do cli qualify "${COMMON[@]}" --backend "$b"; done
cli solo "${COMMON[@]}" "${STUDY[@]}" --only "$ONLY" --reps "${REPS:-2}"
cli plan "${COMMON[@]}" "${STUDY[@]}" --only "$ONLY" --allow-problems
cli parallel "${COMMON[@]}" "${STUDY[@]}" --only "$ONLY"
cli analyze "${COMMON[@]}" "${STUDY[@]}" --only "$ONLY"
