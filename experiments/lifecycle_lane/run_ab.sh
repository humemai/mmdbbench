#!/usr/bin/env bash
# One claim of the lifecycle lane study, started by the host's Worker as `bash ./run_ab.sh` with OUT=<phase> in the environment (PREREG-lifecycle-lane.md).
# Phases, in this order, one claim each: inputs, check, growth, kill, series, solo, plan, parallel (or par: plan, parallel and analyze), analyze.
# Environment: LL_DATA (the data root: the schedules and inputs.json), LL_WORK (the study folder), LL_RUN (run name, YY.MM), HUMEM_HOST_CPUS (the solo lane's cpus, default 0-11),
# LL_MEM_GB (memory cap of one cell, default 24), LL_PROFILE (small by default; `inputs` only), LL_BACKENDS, LL_REAL (engines that run), LL_KILLS (kills per life, default 10),
# LL_SETTLE_S (the wait before size is read: a PLACEHOLDER until measured).
# `inputs`, `check`, `growth`, `kill` and `series` are the lane's own runs; the timed passes are `solo` and `parallel`. Nothing here is started by hand on the mini.
# Parallel pass (shared queue, humemai/mmdbbench#378): the workers follow from the cores (HUMEM_HOST_CPUS, else the affinity; worker_sets.py). QUEUE_BUDGET_GB, QUEUE_MARGIN_MB. No defaults: the pass refuses to start without them (set after humem-ops#771). QUEUE_PEAK_FALLBACK_GB (optional, `plan` only): the memory cap in GiB that a cell with no measured solo peak is queued at; QUEUE_CALIBRATION_FIRST_GB is refused here (#676): a kill cell recovers in an inner container whose out-of-memory kill the breach check cannot see, so this lane calibrates at the fallback cap only.
set -euo pipefail
[ -z "${QUEUE_CALIBRATION_FIRST_GB:-}" ] || { echo "QUEUE_CALIBRATION_FIRST_GB is not used by the lifecycle lane: it calibrates at the fallback cap only (#676); unset it" >&2; exit 2; }
OUT=${OUT:?OUT is the phase: inputs, check, growth, kill, series, solo, plan, parallel, analyze or par}
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
HUMEMDB=$(sed -n 's/^VERSION = "\([^"]*\)".*/\1/p' "$HERE/../humemdb_pin.py")  # the one HumemDB pin
: "${HUMEMDB:?no VERSION in humemdb_pin.py}"
CLI=${LL_CLI:-$HERE/lifecycle_cli.py}
LL_DATA=${LL_DATA:?LL_DATA is the data root}
LL_WORK=${LL_WORK:?LL_WORK is the study folder}
LL_RUN=${LL_RUN:?LL_RUN is the run name, YY.MM}
CPUS=${HUMEM_HOST_CPUS:-0-11}
PROFILE=${LL_PROFILE:-small}
# `arcadedb_embedded_native` is not in the default: its wheel (`arcadedb`) cannot share an environment with `arcadedb-jvm` (the same import name, #794); name it in LL_BACKENDS (and LL_REAL) in a claim without `arcadedb_embedded`: the script then installs the `arcadedb` wheel instead of `arcadedb-jvm`.
BACKENDS=${LL_BACKENDS:-arcadedb_embedded,arcadedb,arcadedb_server_native,arangodb,surrealdb_embedded,surrealdb_served,humemdb,postgresql,sqlite}
REAL=${LL_REAL:-sqlite}
# The embedded ArcadeDB wheel of the selection: the two wheels share the import name, so a run installs one. A selection that names both embedded builds is refused (run them as two claims).
case ",$BACKENDS,$REAL," in
  *,arcadedb_embedded_native,*)
    case ",$BACKENDS,$REAL," in *,arcadedb_embedded,*) echo "LL_BACKENDS or LL_REAL names arcadedb_embedded and arcadedb_embedded_native: their wheels cannot share an environment, run them as two claims" >&2; exit 2 ;; esac
    LL_ARCADE_PACKAGE=arcadedb==26.12.1.post1 ;;
esac
cli() { uv run --no-project --with "humemdb==$HUMEMDB" --with numpy==2.5.5 --with duckdb==2.0.1 --with sqlean.py==3.54.1.0 --with "${LL_ARCADE_PACKAGE:-arcadedb-jvm==26.12.1.post1}" --with python-arango==8.3.8 --with ladybug==0.24.0 --with neo4j==6.4.1 --with 'psycopg[binary]==3.3.11' --with pyarrow==27.0.0 --with pymongo==4.20.3 --with qdrant-client==1.21.0 --with redis==8.2.1 --with requests==2.34.2 --with 'surrealdb[embedded]==3.0.0' python -I "$CLI" "$@"; }
COMMON=(--data-root "$LL_DATA" --work "$LL_WORK" --mem-gb "${LL_MEM_GB:-24}" --cpus "$CPUS" --kills "${LL_KILLS:-10}" --settle-s "${LL_SETTLE_S:-0}")
STUDY=(--backends "$BACKENDS" --scale "$PROFILE" --solo-cpus "$CPUS" ${QUEUE_BUDGET_GB:+--budget-gb "$QUEUE_BUDGET_GB"} ${QUEUE_MARGIN_MB:+--margin-mb "$QUEUE_MARGIN_MB"} --run-name "$LL_RUN")
cell() { cli cell "${COMMON[@]}" --cell-json "{\"backend\": \"$1\", \"lane\": \"lifecycle\", \"scale\": \"$PROFILE\", \"workload\": \"$2\", \"durability_class\": \"$3\"}"; }
mkdir -p "$LL_WORK"
case "$OUT" in
  inputs)  cli make-inputs --data-root "$LL_DATA" --profile "$PROFILE" ;;
  check)   cli check-data "${COMMON[@]}"; cli prepare "${COMMON[@]}" ;;
  growth)  for b in ${REAL//,/ }; do cell "$b" growth bounded; done ;;
  kill)    for b in ${REAL//,/ }; do for k in $(cli kill-classes --backend "$b"); do cell "$b" kill "$k"; done; done ;;
  series)  cli series --work "$LL_WORK" ;;
  solo)    cli solo "${COMMON[@]}" "${STUDY[@]}" ;;
  plan)    cli plan "${COMMON[@]}" "${STUDY[@]}" ${QUEUE_PEAK_FALLBACK_GB:+--peak-fallback-gb "$QUEUE_PEAK_FALLBACK_GB"} ;;
  parallel) cli parallel "${COMMON[@]}" "${STUDY[@]}" ;;
  analyze) cli analyze "${COMMON[@]}" "${STUDY[@]}" ;;
  par)     cli plan "${COMMON[@]}" "${STUDY[@]}" ${QUEUE_PEAK_FALLBACK_GB:+--peak-fallback-gb "$QUEUE_PEAK_FALLBACK_GB"}; cli parallel "${COMMON[@]}" "${STUDY[@]}"; cli analyze "${COMMON[@]}" "${STUDY[@]}" ;;
  preflight) CLI="$HERE/../small_pass.py" cli preflight lifecycle "$BACKENDS" ;;  # every engine of the list has its class, packages and image: run it before the first load
  smoke)   ready=$(CLI="$HERE/../small_pass.py" cli ready lifecycle "$BACKENDS") && [ -n "$ready" ] && for b in ${ready//,/ }; do CLI="$HERE/../adapter_ci.py" cli run --lane lifecycle --backend "$b" --work "${LL_WORK}/smoke/$b" || exit 1; done ;;  # the adapter CI job of each engine whose image is here
  *) echo "unknown OUT=$OUT" >&2; exit 2 ;;
esac
