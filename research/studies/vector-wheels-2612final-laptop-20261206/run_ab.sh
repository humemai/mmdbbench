#!/usr/bin/env bash
# The runner of a bindings study kit (the same file in every such kit): the questions, arms, figures and rules are in PREREG.md, the
# pins and sizes in config.env, what is specific to the study in plan.py, cell.py, tmpl.py and score.py.
# The laptop's Worker runs `bash ./run_ab.sh` here on a laptop compare lane (compare1 to compare4; each lane has its own two cores and its own per-core-pair timed lock) with OUT=<label>; output in log.txt of the output folder.
# Labels: smoke (smoke2, smoke3): every unit and arm at small sizes, one rehearsal. Never a result. Writes smoke/PASS-<unit>.
#         <study>-n1, <study>-n2, ...: one run each of the study; they share the folder <study>/ and go on where the last run ended.
#         <study>-r2-n1, ...: the one declared rerun, after a finished <study> that did not read every figure.
# The desktop (code, chrome, claude) is held on cores 0-3 by the Worker for the length of the job (desktop_cpus in the Worker's worker.toml,
# humem-ops#633); this script only checks that it is, and refuses with exit 4 when it is not. A run can start at any hour.
# Exit: 0 read, 2 usage, a changed kit, an open pin or a failed preflight, 3 not every figure read, 4 identity,
# wheel, confinement or rehearsal failure, 5 not confined to the lane's cores, 6 a unit stopped on failed runs, 7 the time limit of the run
# (KIT_MAX_SECONDS) came first and the next label goes on, 124 time limit. END_CODES declares 3 and 7 as ends of a finished run.
# KIT_DRYRUN=1 (needs KIT_OUT_ROOT and KIT_STANDIN_ENV, the file `fill.py standin` wrote): the same path with stand-in wheels, tiny sizes
# and no host checks. It tests the kit and measures nothing.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$HERE"
export PATH="$HOME/.local/bin:$PATH"
export PYTHONDONTWRITEBYTECODE=1
export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"
set -a
# shellcheck source=config.env
. "$HERE/config.env"
set +a
DRY="${KIT_DRYRUN:-0}"
OUT="${OUT:-}"

(cd "$HERE" && sha256sum --quiet -c SHA256SUMS) || {
    echo "the kit differs from SHA256SUMS: a partial copy or an edit" >&2
    exit 2
}
KIT_SHA="$(sha256sum SHA256SUMS | cut -d' ' -f1)"
export KIT_SHA KIT_DRYRUN="$DRY"
PLAINPY=(uv run --no-project --quiet --python "$KIT_PYTHON" python -I -B)
parsed="$("${PLAINPY[@]}" "$HERE/study.py" label "$OUT")" || exit 2
read -r STUDY OUTNAME NIGHT NIGHTS <<<"$parsed"
export KIT_NIGHT="$NIGHT" KIT_NIGHTS="$NIGHTS"

ROOT="$HERE"
if [ "$DRY" = 1 ]; then
    ROOT="${KIT_OUT_ROOT:?a dry run needs KIT_OUT_ROOT}"
    set -a
    # the stand-in wheels replace every pin of config.env
    . "${KIT_STANDIN_ENV:?a dry run needs KIT_STANDIN_ENV (fill.py standin writes it)}"
    set +a
    export KIT_WORK="$ROOT/work"
fi
export KIT_ROOT="$ROOT"
O="$ROOT/$OUTNAME"

open_pins="$(env | grep -E '^KIT_[A-Z0-9_]+=PENDING$' | cut -d= -f1 | sort | tr '\n' ' ' || true)"
if [ -n "$open_pins" ]; then
    echo "refused: pins are not filled in yet (fill.py pypi): $open_pins" >&2
    exit 2
fi
mkdir -p "$O"

allowed="$(sed -n 's/^Cpus_allowed_list:[[:space:]]*//p' /proc/self/status)"
lane="${HUMEM_HOST_LANE:-}"
cpus="${HUMEM_HOST_CPUS:-}"
if [ "$DRY" != 1 ]; then
    if [ -z "$cpus" ] || [ "$allowed" != "$cpus" ] || [ "$(nproc)" != 2 ] || ! [[ "$lane" =~ ^(compare[1-4]|timed)$ ]]; then
        printf 'refused: Cpus_allowed_list=%s HUMEM_HOST_CPUS=%s HUMEM_HOST_LANE=%s nproc=%s; this study needs the two cores of a laptop compare lane (compare1 to compare4)\n' \
            "$allowed" "$cpus" "$lane" "$(nproc)" | tee "$O/REFUSED.txt" >&2
        exit 5
    fi
fi

if [ "$STUDY" != smoke ] && [ -f "$O/kit.sha256" ] && [ "$(cat "$O/kit.sha256")" != "$KIT_SHA" ]; then
    echo "$O holds results of another version of this kit: they are not mixed" >&2
    exit 2
fi
if [ "$STUDY" != smoke ] && [ "$OUTNAME" != "$STUDY" ]; then
    first="$ROOT/$STUDY/verdict.json"
    if [ ! -f "$first" ] || ! grep -q '"rerun_allowed": true' "$first"; then
        echo "$OUT is only for a finished $STUDY that did not read every figure" >&2
        exit 2
    fi
fi
if [ "$STUDY" != smoke ] && [ -f "$O/verdict.json" ] && grep -q '"final": true' "$O/verdict.json"; then
    echo "$O already has its final verdict ($O/analysis.txt): nothing to run"
    exit 0
fi
if [ "$STUDY" != smoke ] && ! find "$ROOT" -mindepth 2 -maxdepth 2 -path '*/smoke*/PASS-*' -exec grep -lxF -- "$KIT_SHA" {} + 2>/dev/null | grep -q .; then
    echo "no passed rehearsal of this kit below $ROOT: queue OUT=smoke first" >&2
    exit 4
fi

# the run's time limit is KIT_MAX_SECONDS (config.env), not a time of day; the last unit-round is expected to end 15 minutes before it
now="$(date +%s)"
if [ "$DRY" = 1 ] || [ "$STUDY" = smoke ]; then
    KIT_DEADLINE="${KIT_DRY_DEADLINE:-0}"
else
    KIT_DEADLINE=$((now + KIT_MAX_SECONDS - 900))
fi
export KIT_DEADLINE
if [ "$STUDY" = smoke ]; then export KIT_SCALE=smoke; else export KIT_SCALE=full; fi
if [ "$DRY" = 1 ]; then
    export KIT_SCALE=dry
    export KIT_ROUNDS="${KIT_DRY_ROUNDS:-2}" KIT_MAXR="${KIT_DRY_ROUNDS:-2}" KIT_SMOKE_ROUNDS="${KIT_DRY_ROUNDS:-2}"
fi
rm -f "$O/analysis.txt"
if [ "$STUDY" = smoke ]; then rm -rf -- "$O/ab" "$O/side" "$O/units" "$O"/*.json "$O"/PASS-*; fi
printf '%s\n' "$KIT_SHA" >"$O/kit.sha256"

{
    printf 'started %s\nhost %s\nkernel %s\nlabel %s\nstudy %s\nkit %s\ndry %s\n' "$(date -Is)" "$(hostname)" "$(uname -srm)" "$OUT" "$STUDY" "$KIT_SHA" "$DRY"
    printf 'uv %s\nnproc %s\nCpus_allowed_list %s\n' "$(uv --version)" "$(nproc)" "$allowed"
    printf 'HUMEM_HOST_LANE=%s HUMEM_HOST_CPUS=%s HUMEM_HOST_LANE_CLASS=%s HUMEM_HOST_CELL_CLASS=%s\n' "$lane" "$cpus" "${HUMEM_HOST_LANE_CLASS:-}" "${HUMEM_HOST_CELL_CLASS:-}"
    printf 'KIT_DEADLINE %s\n' "$KIT_DEADLINE"
    printf 'no_turbo %s\ngovernor %s\n' "$(cat /sys/devices/system/cpu/intel_pstate/no_turbo 2>/dev/null || echo unread)" "$(cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor 2>/dev/null || echo unread)"
    grep -E 'MemTotal|MemAvailable' /proc/meminfo
    grep -m1 'model name' /proc/cpuinfo
    env | grep -E '^KIT_' | sort | sed 's/^/effective /'
} >>"$O/env.txt"

# the two environments come from the uv cache; the network is used only if the cache does not hold them
read -r -a DEPS <<<"$KIT_DEPS"
WITH=()
for d in "${DEPS[@]}"; do WITH+=(--with "$d"); done
env_ok() { # extra uv arguments
    (cd / && uv run --no-project --quiet --python "$KIT_PYTHON" "${WITH[@]}" "$@" python -I -c "import $KIT_IMPORTS") >>"$O/env.txt" 2>&1
}
if UV_OFFLINE=1 env_ok && UV_OFFLINE=1 env_ok --with "$KIT_DEPS_JVM"; then
    export UV_OFFLINE=1
elif ! { env_ok && env_ok --with "$KIT_DEPS_JVM"; }; then
    echo "the Python environment cannot be built (see $O/env.txt)" >&2
    exit 4
fi
STUDYPY=("${PLAINPY[@]}" "$HERE/study.py")

trap 'exit 143' TERM INT HUP

if [ "$DRY" != 1 ]; then
    free_gb="$(df -BG --output=avail "$HERE" | tail -n 1 | tr -dc '0-9')"
    avail_gb="$(awk '/^MemAvailable:/{printf "%d", $2 / 1048576}' /proc/meminfo)"
    if [ "$free_gb" -lt "$KIT_MIN_FREE_GB" ] || [ "$avail_gb" -lt "$KIT_MIN_AVAIL_GB" ]; then
        echo "too little room: ${free_gb} GB free disk (need $KIT_MIN_FREE_GB), ${avail_gb} GB available memory (need $KIT_MIN_AVAIL_GB)" >&2
        exit 2
    fi
    "${STUDYPY[@]}" noise-fresh >>"$O/env.txt" || {
        echo "the interference sampler laptop-noise.service has no fresh sample (see $O/env.txt)" >&2
        exit 2
    }
    "${STUDYPY[@]}" trees >>"$O/env.txt" || {
        echo "an unzipped wheel differs from its pin (see $O/env.txt)" >&2
        exit 4
    }
    if [ -e "$HOME/build-scratch/.laptop-quiet" ]; then echo "note: $HOME/build-scratch/.laptop-quiet exists (a heavy job asked for quiet)" | tee -a "$O/env.txt"; fi
    exec 9>>"$HOME/build-scratch/laptop-timed-${cpus//,/-}.lock"
    flock -w 1800 9 || {
        echo "refused: another timed runner holds $HOME/build-scratch/laptop-timed-${cpus//,/-}.lock" >&2
        exit 2
    }
    # the Worker confines the desktop to cores 0-3 before this job starts (humem-ops#633); the measurement needs it, so it is checked
    "${STUDYPY[@]}" confined >>"$O/env.txt" || {
        echo "the desktop is not confined to cores 0-3: is desktop_cpus set in the Worker's worker.toml? (see $O/env.txt)" >&2
        exit 4
    }
    seconds="$KIT_MAX_SECONDS"
    if [ "$STUDY" = smoke ] && [ "$seconds" -gt "$KIT_SMOKE_SECONDS" ]; then seconds="$KIT_SMOKE_SECONDS"; fi
else
    seconds="${KIT_DRY_SECONDS:-1800}"
fi

rc=0
timeout --kill-after=30 "$seconds" "${STUDYPY[@]}" run "$STUDY" "$O" 2>&1 | tee -a "$O/log.txt" || rc=$?
if [ "$DRY" != 1 ]; then "${STUDYPY[@]}" widened >>"$O/env.txt" || true; fi
if [ "$STUDY" = smoke ] && [ -f "$O/verdict.json" ] && { [ "$rc" = 0 ] || [ "$rc" = 3 ] || [ "$rc" = 6 ]; }; then
    # a unit passes the rehearsal on its own: the studies skip a unit that did not
    passed=0
    total=0
    for u in $KIT_UNITS; do
        total=$((total + 1))
        if grep -qE "\"$u\": true" "$O/verdict.json"; then
            printf '%s\n' "$KIT_SHA" >"$O/PASS-$u"
            passed=$((passed + 1))
        fi
    done
    echo "rehearsal: $passed of $total units passed" | tee -a "$O/log.txt"
    if [ "$passed" = "$total" ]; then rc=0; else rc=6; fi
fi
printf 'finished %s rc %s\n' "$(date -Is)" "$rc" >>"$O/env.txt"
rm -rf -- "${KIT_WORK/#\~/$HOME}/run"
if [ -f "$O/analysis.txt" ]; then cat "$O/analysis.txt"; fi
if [ "$rc" = 7 ]; then echo "PARTIAL: the time limit of the run came first; queue the next label of this study (OUT=${OUTNAME}-n$((NIGHT + 1)))"; fi
echo "exit $rc: report in $O/analysis.txt"
exit "$rc"
