#!/usr/bin/env bash
# One claim of the table-lane study, started by the host's Worker as `bash ./run_ab.sh` with OUT=<phase> in the environment (PREREG-pass-1.md).
# Phases: check, load, qualify, solo, then plan, parallel, analyze (or `par`, the three in one claim). The second pass (PREREG-pass-2) adds reuse (import the
# solo rows of the first pass, then the solo runs of TL_ONLY), and the parallel pass is one shared queue. Run them in this order, one claim each; each reads what the earlier ones wrote under $TL_WORK.
# Every write cell runs in the class `bounded`; `solo` also runs the check cell `read_modify_write@strict` (n=3), which the parallel phases leave out.
# Environment: TL_DATA (the dbgen folder: data/, updates/, queries-validation/, answers/), TL_WORK (the study folder), TL_RUN (run name, YY.MM),
# HUMEM_HOST_CPUS (the solo lane's cpus, default 0-11), TL_MEM_GB (memory cap of one cell, default 24: two caps fit in 48 GB),
# TL_KEEP_RUN_COPIES=1 keeps the per-run database copies under $TL_WORK/run after the last phase (by default `analyze` and `par` remove the files of 10 MB or more there with `humemops worker cleanup-out`; the stores, rows and verdicts stay, humem-ops#743).
# TL_ONLY (comma list of workloads for `solo`, e.g. q17), TL_SOLO_ROWS and TL_SOLO_SHA256 (reuse), TABLELANES_PG_IMAGE (default: the digest pinned in table_engines.py; `docker pull` it first).
# Parallel pass (shared queue, humemai/mmdbbench#378): QUEUE_WORKERS (equal pinned cpusets separated by '/', e.g. 0-3/4-7), QUEUE_BUDGET_GB, QUEUE_MARGIN_MB. No defaults: the pass refuses to start without them (set after humem-ops#771). QUEUE_PEAK_FALLBACK_GB (optional, `plan` only): the memory cap in GiB that a cell with no measured solo peak is queued at; QUEUE_CALIBRATION_FIRST_GB (optional, with it, `plan` only): a cell with no measured peak is first calibrated at this smaller cap in GiB so several calibration runs fit the budget at once, and again at the fallback cap if it goes over (#676); without it such a cell stays solo only.
set -euo pipefail
OUT=${OUT:?OUT is the phase: check, load, qualify, solo, plan, parallel, analyze or par}
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
CLI=${TL_CLI:-$HERE/table_cli.py}
TL_DATA=${TL_DATA:?TL_DATA is the dbgen output folder}
TL_WORK=${TL_WORK:?TL_WORK is the study folder}
TL_RUN=${TL_RUN:?TL_RUN is the run name, YY.MM}
CPUS=${HUMEM_HOST_CPUS:-0-11}
BACKENDS=${TL_BACKENDS:-arcadedb_embedded,arcadedb_server,arcadedb_server_native,arangodb,surrealdb_embedded,surrealdb,humemdb,sqlite,postgresql,duckdb}
cli() { uv run --no-project --python 3.12 --with python-arango==8.3.8 --with 'surrealdb[embedded]==3.0.0' --with humemdb==0.4.1 --with duckdb==2.0.1 --with sqlean.py==3.54.1.0 --with arcadedb-jvm==26.12.1.post1 --with 'psycopg[binary]==3.3.10' python -I "$CLI" "$@"; }
COMMON=(--data-root "$TL_DATA" --work "$TL_WORK" --mem-gb "${TL_MEM_GB:-24}" --cpus "$CPUS")
STUDY=(--backends "$BACKENDS" --solo-cpus "$CPUS" ${QUEUE_WORKERS:+--workers "$QUEUE_WORKERS"} ${QUEUE_BUDGET_GB:+--budget-gb "$QUEUE_BUDGET_GB"} ${QUEUE_MARGIN_MB:+--margin-mb "$QUEUE_MARGIN_MB"} --run-name "$TL_RUN")
mkdir -p "$TL_WORK"
# A query that passes the cap is written as `over cap` and ends the process with code 3; the next start goes on with the next query, so 22 queries need at most 22 more starts.
qualify_one() {
  local rc n
  for n in {0..22}; do
    rc=0; cli qualify "${COMMON[@]}" --backend "$1" || rc=$?
    [ "$rc" = 3 ] || return "$rc"
    echo "$1: a query passed the cap and is recorded; going on with the next query"
  done
  return 3
}
# End of the study: the per-run copies of the stores (370 run folders, 571 GB in the second pass) are regenerable and filled the mini's disk on 2026-12-03 (humem-ops#743). Best effort: a missing command never fails the phase.
cleanup() {
  [ "${TL_KEEP_RUN_COPIES:-0}" = 1 ] && { echo "cleanup: TL_KEEP_RUN_COPIES=1, the run copies stay"; return 0; }
  if command -v humemops >/dev/null 2>&1; then humemops worker cleanup-out "$TL_WORK" || true
  elif [ -d "$HOME/repos/tae898/humem-ops" ]; then (cd "$HOME/repos/tae898/humem-ops" && uv run --no-sync humemops worker cleanup-out "$TL_WORK") || true
  else echo "cleanup: humemops not found, the run copies stay in $TL_WORK/run" >&2; fi
}
case "$OUT" in
  check)   cli check-data "${COMMON[@]}"; cli prepare "${COMMON[@]}" ;;
  load)    for b in ${BACKENDS//,/ }; do cli load "${COMMON[@]}" --backend "$b"; done ;;
  # DuckDB first when it is on the list: its answers at full precision are the reference of the ratio and average columns for every engine that is qualified after it (humemai/mmdbbench#880)
  qualify) first=""; case ",$BACKENDS," in *,duckdb,*) qualify_one duckdb; first=duckdb ;; esac
           for b in ${BACKENDS//,/ }; do [ "$b" = "$first" ] || qualify_one "$b"; done ;;
  solo)    cli solo "${COMMON[@]}" "${STUDY[@]}" ${TL_ONLY:+--only "$TL_ONLY"} ;;
  reuse)   cli import-solo "${COMMON[@]}" --source "${TL_SOLO_ROWS:?TL_SOLO_ROWS is the rows file of the first pass}" --source-sha256 "${TL_SOLO_SHA256:?TL_SOLO_SHA256}"
           cli solo "${COMMON[@]}" "${STUDY[@]}" --only "${TL_ONLY:?TL_ONLY names the new cells}" ;;
  plan)    cli plan "${COMMON[@]}" "${STUDY[@]}" ${QUEUE_PEAK_FALLBACK_GB:+--peak-fallback-gb "$QUEUE_PEAK_FALLBACK_GB"} ${QUEUE_CALIBRATION_FIRST_GB:+--calibration-first-gb "$QUEUE_CALIBRATION_FIRST_GB"} ;;
  parallel) cli parallel "${COMMON[@]}" "${STUDY[@]}" ;;
  analyze) cli analyze "${COMMON[@]}" "${STUDY[@]}"; cleanup ;;
  par)     cli plan "${COMMON[@]}" "${STUDY[@]}" ${QUEUE_PEAK_FALLBACK_GB:+--peak-fallback-gb "$QUEUE_PEAK_FALLBACK_GB"} ${QUEUE_CALIBRATION_FIRST_GB:+--calibration-first-gb "$QUEUE_CALIBRATION_FIRST_GB"}; cli parallel "${COMMON[@]}" "${STUDY[@]}"; cli analyze "${COMMON[@]}" "${STUDY[@]}"; cleanup ;;
  preflight) CLI="$HERE/../small_pass.py" cli preflight table "$BACKENDS" ;;  # every engine of the list has its class, packages and image: run it before the first load
  smoke)   ready=$(CLI="$HERE/../small_pass.py" cli ready table "$BACKENDS") && [ -n "$ready" ] && for b in ${ready//,/ }; do CLI="$HERE/../adapter_ci.py" cli run --lane table --backend "$b" --work "${TL_WORK}/smoke/$b" || exit 1; done ;;  # the adapter CI job of each engine whose image is here
  *) echo "unknown OUT=$OUT" >&2; exit 2 ;;
esac
