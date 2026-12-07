#!/usr/bin/env bash
# First run of the document lanes (humemai/mmdbbench#329) on REAL OpenAlex works on the LAPTOP: release 2026-10-14, small = 1,000,000 works. A rehearsal, never a published run.
# The Worker starts it as `bash ./run_ab.sh` with OUT=<phase> in the environment, one claim per phase, in this order:
#   OUT=inputs   BULK lane. sha256 of the copied sampling kit against the mini's manifests (verify_fetch.py), then the harness's `inputs` (data root: load/ links, the insert set of 12,000 works)
#   OUT=check    BULK lane. harness `check-data` and `prepare` (draws the parameters, counts every binding's matches, computes the oracle answers)
#   OUT=load     BULK lane. harness `load` of sqlite, duckdb, postgresql, arcadedb_embedded (the PostgreSQL image is pinned by digest in the harness; docker must be up)
#   OUT=qualify  BULK lane. harness `qualify` and `capabilities` of the same four (untimed)
#   OUT=solo     SOLO lane. a small timed smoke: workloads SMOKE_ONLY of the four engines, one repetition (the check cell D02@strict keeps its n=3), foreign containers allowed (smoke only). Rows are a smoke, never data of the study.
# Untimed phases are classless claims (no cell_class); the smoke is a solo claim. Results below ./results/$OUT: run.log (last line FINAL PASS or FINAL FAIL), env.txt.
# Rows and stores live under WORK_ROOT (~/build-scratch/document-lanes-real-20261205/work), on disk. DL_LOCAL=1 skips the lane check (a laptop rehearsal by hand: never for a result).
# Exit: 0 PASS, 1 a step failed, 2 usage, SHA256SUMS differ, wrong lane or harness commit, 4 the copied data differs from the mini's manifests, 5 not confined to the lane's cpus.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$HERE"
export PATH="$HOME/.local/bin:$PATH"
set -a
# shellcheck source=config.env
. "$HERE/config.env"
set +a
OUT="${OUT:-}"
# A rerun takes a fresh label with a number (inputs2, load2 ...): the phase is the label without its digits, the results folder is the label.
PHASE="${OUT%%[0-9]*}"
# x labels (loadx, qualifyx, soloallx, each with an optional number): the same phases for the engine classes written after the pin of config.env (#366 ArangoDB, #367 MongoDB, #368 SurrealDB, #371 Elasticsearch),
# with the harness of XHARNESS_SHA (a second worktree), only X_ENGINES, and their python clients. A label that ends in xcrate (loadxcrate, qualifyxcrate, soloallxcrate) runs cratedb alone, the same way.
# The stores, params.json and golden.json.gz of the first four engines in WORK_ROOT are shared and untouched (document_data.py is the same in both commits, so the params and the golden answers still hold).
XMODE=0
XCRATE=0
XWITH=""
case "$PHASE" in
*xcrate) PHASE="${PHASE%xcrate}"; XMODE=1; XENG=cratedb; XCRATE=1 ;;
*x) PHASE="${PHASE%x}"; XMODE=1; XENG="$X_ENGINES" ;;
esac
if [ "$XMODE" = 1 ]; then
    # loadx2: the load of the engines that are not stored yet (mongodb loaded in loadx and its store stays); qualifyx2 and soloallx2 take all of X_ENGINES again
    if [ "$OUT" = loadx2 ]; then XENG="$X_LOAD2_ENGINES"; fi
    HARNESS="$XHARNESS"; HARNESS_SHA="$XHARNESS_SHA"; DL_BACKENDS="$XENG"; DL_REAL="$XENG"
    XWITH="--with python-arango==8.3.8 --with surrealdb==2.0.0 --with pymongo==4.20.2 --with elasticsearch==9.5.1"
    # cratedb has its own harness worktree (its class merged after the other four) and client
    if [ "$XCRATE" = 1 ]; then HARNESS="$XHARNESS_CRATE"; HARNESS_SHA="$XHARNESS_CRATE_SHA"; XWITH="--with crate==2.4.0"; fi
    case "$PHASE" in load | qualify | soloall) ;; *) echo "an x label is load, qualify or soloall, got '$OUT'" >&2; exit 2 ;; esac
fi
# soloall: the same smoke over every workload of the lane (no --only), one repetition
SOLO_ALL=0; if [ "$PHASE" = soloall ]; then PHASE=solo; SOLO_ALL=1; fi
case "$PHASE" in
inputs | check | load | qualify | solo) ;;
*) echo "OUT must be inputs, check, load, qualify or solo, with an optional number (load2), got '$OUT'" >&2; exit 2 ;;
esac
sha256sum --quiet -c SHA256SUMS || { echo "the files differ from SHA256SUMS: copy the kit again, never edit it" >&2; exit 2; }
if [ "$PHASE" = solo ]; then WANT=solo; DEFAULT_CPUS="$SOLO_CPUS"; else WANT=bulk; DEFAULT_CPUS="$BULK_CPUS"; fi
cpus="${HUMEM_HOST_CPUS:-$DEFAULT_CPUS}"
R="$HERE/results/$OUT"
mkdir -p "$R" "$WORK_ROOT"
if [ "${DL_LOCAL:-0}" != 1 ]; then
    if [ "${HUMEM_HOST_LANE:-}" != "$WANT" ]; then echo "refused: HUMEM_HOST_LANE=${HUMEM_HOST_LANE:-} but OUT=$OUT runs on the $WANT lane (DL_LOCAL=1 for a rehearsal)" | tee "$R/REFUSED.txt" >&2; exit 2; fi
    allowed="$(sed -n 's/^Cpus_allowed_list:[[:space:]]*//p' /proc/self/status)"
    expand() { local part a b; for part in ${1//,/ }; do a=${part%-*}; b=${part#*-}; seq "$a" "$b"; done | tr '\n' ' '; }
    if [ "$(expand "$allowed")" != "$(expand "$cpus")" ]; then
        printf 'refused: Cpus_allowed_list=%s HUMEM_HOST_CPUS=%s; the phase must run confined to its lane\n' "$allowed" "$cpus" | tee "$R/REFUSED.txt" >&2
        exit 5
    fi
fi
head_sha="$(git -C "$HARNESS" rev-parse HEAD 2>/dev/null || true)"
if [ "$head_sha" != "$HARNESS_SHA" ]; then echo "refused: harness $HARNESS is at '$head_sha', pinned $HARNESS_SHA" | tee "$R/REFUSED.txt" >&2; exit 2; fi
if [ -n "$(git -C "$HARNESS" status --porcelain --untracked-files=no)" ]; then echo "refused: harness checkout has local edits" | tee "$R/REFUSED.txt" >&2; exit 2; fi
case "$WORK_ROOT" in /tmp/* | /dev/shm/*) echo "refused: WORK_ROOT $WORK_ROOT is RAM" >&2; exit 2 ;; esac
{
    printf 'started %s\nhost %s\nkernel %s\nlabel %s\nCpus_allowed_list %s\nnice %s\nharness %s\n' "$(date -Is)" "$(hostname)" "$(uname -srm)" "$OUT" "$(sed -n 's/^Cpus_allowed_list:[[:space:]]*//p' /proc/self/status)" "$(nice)" "$head_sha"
    printf 'HUMEM_HOST_LANE=%s HUMEM_HOST_CPUS=%s HUMEM_HOST_LANE_CLASS=%s HUMEM_HOST_MEMORY_GB=%s\n' "${HUMEM_HOST_LANE:-}" "$cpus" "${HUMEM_HOST_LANE_CLASS:-}" "${HUMEM_HOST_MEMORY_GB:-}"
    grep -E 'MemTotal|MemAvailable' /proc/meminfo
    df -h "$WORK_ROOT" 2> /dev/null || true
    printf 'kit sums:\n'
    cat SHA256SUMS
} >> "$R/env.txt"
export DL_KIT="$KIT_DATA" DL_DATA DL_WORK DL_RUN DL_K DL_PROFILE DL_MEM_GB DL_BACKENDS DL_REAL HUMEM_HOST_CPUS="$cpus"
rc=0
: > "$R/run.log"
run() {
    local PYV=3.12
    case "$PHASE" in
    inputs)
        # The copy from the mini is a background rsync of the session that queued this kit (fetch_from_mini.sh in WORK_ROOT); wait for it, with a deadline.
        local waited=0
        while ! { grep -q '^FETCH DONE small' "$WORK_ROOT/fetch-small.log" && grep -q '^FETCH DONE pool' "$WORK_ROOT/fetch-pool.log"; } 2> /dev/null; do
            if [ "$waited" -ge "$FETCH_WAIT_S" ]; then echo "the copy of the sampling kit is not done after ${FETCH_WAIT_S}s (no FETCH DONE line in fetch-small.log and fetch-pool.log)"; return 4; fi
            sleep 60
            waited=$((waited + 60))
        done
        uv run --no-project --quiet --python "$PYV" python -I "$HERE/verify_fetch.py" "$KIT_DATA" && OUT="$PHASE" bash "$HARNESS/experiments/document_lanes/run_ab.sh"
        ;;
    check | load | qualify)
        OUT="$PHASE" bash "$HARNESS/experiments/document_lanes/run_ab.sh"
        ;;
    solo)
        # The harness's solo phase has no flag for a smoke; the same command line, with one repetition and foreign containers allowed.
        local A=${cpus%%-*} Z=${cpus##*-}
        local MID=$(((A + Z) / 2))
        # shellcheck disable=SC2086
        uv run --no-project --with duckdb==2.0.1 --with arcadedb-jvm==26.11.1 --with 'psycopg[binary]==3.3.9' $XWITH python -I "$HARNESS/experiments/document_lanes/document_cli.py" solo \
            --data-root "$DL_DATA" --work "$DL_WORK" --mem-gb "$DL_MEM_GB" --cpus "$cpus" --profile "$DL_PROFILE" \
            --backends "$DL_BACKENDS" --solo-cpus "$cpus" --slot-a "$A-$MID" --slot-b "$((MID + 1))-$Z" --run-name "$DL_RUN" \
            --only "$([ "$SOLO_ALL" = 1 ] && echo "" || echo "$SMOKE_ONLY")" --reps 1 --allow-foreign
        ;;
    esac
}
set +e
run 2>&1 | tee -a "$R/run.log"
rc=${PIPESTATUS[0]}
set -e
if [ "$rc" = 0 ]; then
    echo "FINAL PASS $OUT" | tee -a "$R/run.log"
else
    echo "FINAL FAIL $OUT rc=$rc" | tee -a "$R/run.log"
fi
exit "$rc"
