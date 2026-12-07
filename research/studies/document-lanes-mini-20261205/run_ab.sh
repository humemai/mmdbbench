#!/usr/bin/env bash
# The document lanes (humemai/mmdbbench#329, #337, #195) on the MINI, small size: 1,000,000 real OpenAlex works, all nine engines. One Tower claim per label, in this order:
#   setup      bulk   clone the harness at HARNESS_SHA (detached), check disk, docker and the pinned images. No data.
#   inputs     bulk   verify_inputs.py (sha256 of the sampling kits against their manifests), then the harness `inputs` (the load set and the insert set of 12,000 works)
#   check      bulk   harness `check-data` and `prepare` (seeded parameters, match counts, golden answers in plain Python)
#   loada|loadb|loadc        bulk   harness `load` of GROUP_A (sqlite, duckdb, postgresql, arcadedb_embedded), GROUP_B (arangodb, surrealdb, mongodb), GROUP_C (elasticsearch, cratedb)
#   qualifya|qualifyb|qualifyc  bulk   harness `qualify` and `capabilities` of the same groups (first form with a right answer per cell, untimed)
#   solo       solo   harness `solo`: every cell of the nine engines, n=3, check cell D02@strict n=3 (the timed reference rows)
#   par        solo   REFUSES since 2026-12-06: the two-slot pass of #195 is superseded by a shared queue (balanced shuffle, shared memory budget, equal pinned workers); needs PAR_WORKERS, PAR_CPUS_PER_WORKER
# A label may carry a number for a rerun (load2, loada2): the group or phase is the label without its digits, results/ is per label.
# Never started by hand. The Worker starts it as `bash ./run_ab.sh` with OUT=<label>, HUMEM_HOST_LANE and HUMEM_HOST_CPUS set. DL_LOCAL=1 skips the lane check (a rehearsal, never a result).
# Results: ./results/$OUT/{run.log, env.txt}; rows and stores under WORK_ROOT. Last line of run.log: `FINAL PASS $OUT` or `FINAL FAIL $OUT rc=N`.
# Exit: 0 PASS, 1 a step failed, 2 usage, SHA256SUMS differ, wrong lane or harness commit, 4 inputs differ or a precondition (disk, docker) fails, 5 not confined to the lane's cpus.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$HERE"
export PATH="$HOME/.local/bin:$PATH"
OUT="${OUT:-}"
[ -n "$OUT" ] || { echo "OUT is a label: setup, inputs, check, loada, loadb, loadc, qualifya, qualifyb, qualifyc, solo or par, with an optional number" >&2; exit 2; }
sha256sum --quiet -c SHA256SUMS || { echo "the files differ from SHA256SUMS: copy the kit again, never edit it" >&2; exit 2; }
set -a
# shellcheck source=config.env
. "$HERE/config.env"
set +a
BASE="${OUT%%[0-9]*}"
ENGINES=""
case "$BASE" in
setup | inputs | check) WANT=bulk ;;
loada) WANT=bulk; ENGINES="$GROUP_A"; BASE=load ;;
loadb) WANT=bulk; ENGINES="$GROUP_B"; BASE=load ;;
loadc) WANT=bulk; ENGINES="$GROUP_C"; BASE=load ;;
qualifya) WANT=bulk; ENGINES="$GROUP_A"; BASE=qualify ;;
qualifyb) WANT=bulk; ENGINES="$GROUP_B"; BASE=qualify ;;
qualifyc) WANT=bulk; ENGINES="$GROUP_C"; BASE=qualify ;;
solo | par) WANT=solo; ENGINES="$ALL_ENGINES" ;;
*) echo "unknown label '$OUT'" >&2; exit 2 ;;
esac
if [ "$WANT" = solo ]; then DEFAULT_CPUS="$SOLO_CPUS"; MEM="$DL_MEM_GB_TIMED"; else DEFAULT_CPUS="$BULK_CPUS"; MEM="$DL_MEM_GB"; fi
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
case "$WORK_ROOT" in /tmp/* | /dev/shm/*) echo "refused: WORK_ROOT $WORK_ROOT is RAM" >&2; exit 2 ;; esac
{
    printf 'started %s\nhost %s\nkernel %s\nlabel %s\nCpus_allowed_list %s\nnice %s\n' "$(date -Is)" "$(hostname)" "$(uname -srm)" "$OUT" "$(sed -n 's/^Cpus_allowed_list:[[:space:]]*//p' /proc/self/status)" "$(nice)"
    printf 'HUMEM_HOST_LANE=%s HUMEM_HOST_CPUS=%s HUMEM_HOST_LANE_CLASS=%s HUMEM_HOST_MEMORY_GB=%s\n' "${HUMEM_HOST_LANE:-}" "$cpus" "${HUMEM_HOST_LANE_CLASS:-}" "${HUMEM_HOST_MEMORY_GB:-}"
    grep -E 'MemTotal|MemAvailable' /proc/meminfo
    df -h "$WORK_ROOT" 2> /dev/null || true
    printf 'kit sums:\n'
    cat SHA256SUMS
} >> "$R/env.txt"
free_gb() { df -P --block-size=1G "$WORK_ROOT" | awk 'NR==2 {print $4}'; }
pinned_harness() {
    local head_sha
    head_sha="$(git -C "$HARNESS" rev-parse HEAD 2> /dev/null || true)"
    if [ "$head_sha" != "$HARNESS_SHA" ]; then echo "refused: harness $HARNESS is at '$head_sha', pinned $HARNESS_SHA (run OUT=setup first)" | tee "$R/REFUSED.txt" >&2; return 2; fi
    if [ -n "$(git -C "$HARNESS" status --porcelain --untracked-files=no)" ]; then echo "refused: harness checkout has local edits" | tee "$R/REFUSED.txt" >&2; return 2; fi
    echo "harness $head_sha"
}
export DL_KIT="$KIT_DATA" DL_DATA DL_WORK DL_RUN DL_K DL_PROFILE DL_MEM_GB="$MEM" DL_BACKENDS="${ENGINES:-$ALL_ENGINES}" DL_REAL="${ENGINES:-$ALL_ENGINES}" HUMEM_HOST_CPUS="$cpus"
harness_run() { OUT="$1" bash "$HARNESS/experiments/document_lanes/run_ab.sh"; }
run() {
    local PYV=3.12
    case "$BASE" in
    setup)
        if [ "$(free_gb)" -lt "$MIN_FREE_GB" ]; then echo "disk: $(free_gb) GB free on $WORK_ROOT, the kit needs $MIN_FREE_GB"; return 4; fi
        docker info > /dev/null || { echo "docker is not up"; return 4; }
        if [ ! -d "$HARNESS/.git" ]; then git clone --quiet "$HARNESS_URL" "$HARNESS"; fi
        git -C "$HARNESS" fetch --quiet origin "$HARNESS_SHA" || true
        git -C "$HARNESS" checkout --quiet --detach "$HARNESS_SHA"
        pinned_harness
        local missing=0 img
        for img in $(grep -h -o -E '"[^" ]*@sha256:[0-9a-f]{64}"' "$HARNESS"/experiments/document_lanes/document_engine*.py "$HARNESS/experiments/table_lanes/table_engines.py" | tr -d '"' | sort -u); do
            if docker image inspect "$img" > /dev/null 2>&1; then echo "image present: $img"; else echo "image MISSING: $img"; missing=1; fi
        done
        uv run --no-project --quiet --python "$PYV" python -I -c 'print("uv and python ok")'
        [ "$missing" = 0 ] || { echo "a pinned image is missing: pull it by digest through a claim, never by hand"; return 4; }
        ;;
    inputs)
        pinned_harness && uv run --no-project --quiet --python "$PYV" python -I "$HERE/verify_inputs.py" "$SMALL_ROOT" "$POOL_ROOT" && harness_run inputs
        ;;
    check)
        pinned_harness && /usr/bin/time -v -o "$R/time.txt" bash -c "$(declare -f harness_run); harness_run check"
        ;;
    load | qualify)
        pinned_harness && if [ "$(free_gb)" -lt 30 ]; then echo "disk: $(free_gb) GB free on $WORK_ROOT"; return 4; fi
        harness_run "$BASE"
        ;;
    solo)
        pinned_harness && harness_run solo
        ;;
    par)
        # 2026-12-06: the two-slot pass (slots A cpus 0-5 and B cpus 6-11, 24 GB each, Latin square of neighbour classes) is SUPERSEDED by one shared queue
        # (amendment on humemai/mmdbbench#195): equal pinned workers over the whole host, one shared memory budget with admission by the measured solo peak
        # (peak_memory.tsv), a seeded balanced shuffle of cells x 5 repetitions. The queue driver is a harness change (mmdbbench issue named in the amendment);
        # until the harness commit that has it is pinned here and the worker count is set after the placement study (humem-ops#771), this label refuses.
        echo "refused: par is the superseded two-slot pass; the shared-queue driver is not pinned in this kit yet (see the amendment on humemai/mmdbbench#195)" >&2
        echo "needs PAR_WORKERS and PAR_CPUS_PER_WORKER in config.env, no default, set after the placement study (humem-ops#771)" >&2
        return 2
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
