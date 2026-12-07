#!/usr/bin/env bash
# The runner of the bindings ingest, UDF and callback A/B kit (ArcadeData/arcadedb-python #353): the questions, arms, figures and rules are in PREREG.md, the pins and sizes in config.env, the pairs in plan.sh.
# The laptop's Worker runs `bash ./run_ab.sh` here on a laptop compare lane (compare1 to compare4; each lane has its own two cores and its own per-core-pair timed lock) with OUT=<label>; output in $ROOT/<label folder>/<package>/<pair>/ and night.log of the Worker.
# Labels: smoke: every pair of plan.sh on both packages at small sizes, rounds 0 and 1, one rehearsal, never a result. Writes smoke/PASS.
#         main-n1, main-n2, main-n3: one run each of the study; they share the folder main/ and go on where the last run ended (finished runs are skipped).
# The desktop (code, chrome, claude) is held on cores 0-3 by the Worker for the length of the job (humem-ops#633); this script only checks that it is, and refuses with exit 4 when it is not.
# Exit: 0 read, 2 usage, a changed kit, an open pin or a failed preflight, 3 not every figure read, 4 identity, wheel, confinement or rehearsal failure (or three runs in a row without a RESULT line),
# 5 not confined to the lane's cores, 7 the time limit of the run (KIT_MAX_SECONDS) came first and the next label goes on. END_CODES declares 3 and 7 as ends of a finished run.
# KIT_DRYRUN=1 (needs KIT_OUT_ROOT and KIT_STANDIN_ENV, the file `fill.py standin` wrote): the same path with stand-in wheels, tiny sizes, round 0 only, cores KIT_DRY_CPUS (default 14,15) and no host checks. It tests the kit and measures nothing.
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

if [[ "$OUT" == smoke ]]; then
    STUDY=smoke OUTNAME=smoke NIGHT=1
elif [[ "$OUT" =~ ^main-n([1-9])$ ]] && [ "${BASH_REMATCH[1]}" -le "$KIT_NIGHTS" ]; then
    STUDY=main OUTNAME=main NIGHT="${BASH_REMATCH[1]}"
else
    echo "OUT must be smoke or main-n1..main-n$KIT_NIGHTS; got '$OUT'" >&2
    exit 2
fi

ROOT="$HERE"
if [ "$DRY" = 1 ]; then
    ROOT="${KIT_OUT_ROOT:?a dry run needs KIT_OUT_ROOT}"
    export KIT_STANDIN_ENV="${KIT_STANDIN_ENV:?a dry run needs KIT_STANDIN_ENV (fill.py standin writes it)}"
    set -a
    # the stand-in wheels replace every pin of config.env
    . "$KIT_STANDIN_ENV"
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
    export CPUS="$cpus"
else
    export CPUS="${KIT_DRY_CPUS:-14,15}"
fi

if [ "$STUDY" != smoke ] && [ -f "$O/kit.sha256" ] && [ "$(cat "$O/kit.sha256")" != "$KIT_SHA" ]; then
    echo "$O holds results of another version of this kit: they are not mixed" >&2
    exit 2
fi
if [ "$STUDY" != smoke ] && [ -f "$O/final" ]; then
    echo "$O is already finished ($O/analysis.txt): nothing to run"
    exit 0
fi
if [ "$STUDY" != smoke ] && ! find "$ROOT" -mindepth 2 -maxdepth 2 -path '*/smoke*/PASS' -exec grep -lxF -- "$KIT_SHA" {} + 2>/dev/null | grep -q .; then
    echo "no passed rehearsal of this kit below $ROOT: queue OUT=smoke first" >&2
    exit 4
fi
WHEELS="jvm $KIT_JVM_WHEEL_SHA256 native $KIT_NATIVE_WHEEL_SHA256"
if [ -s "$O/wheel.txt" ] && [ "$(cat "$O/wheel.txt")" != "$WHEELS" ]; then
    echo "$O was started on other wheels: stop (a changed pin is a new kit)" >&2
    exit 2
fi
printf '%s\n' "$WHEELS" >"$O/wheel.txt"

# the run's time limit is KIT_MAX_SECONDS (config.env), not a time of day; no round starts after KIT_DEADLINE (15 minutes before it)
now="$(date +%s)"
if [ "$DRY" = 1 ] || [ "$STUDY" = smoke ]; then
    export KIT_DEADLINE=0 KIT_NOGATE=1
    export BIG="$KIT_SMOKE_BIG" MID="$KIT_SMOKE_MID" ROUNDS="$KIT_SMOKE_ROUNDS" MAX="$KIT_SMOKE_ROUNDS"
else
    export KIT_DEADLINE=$((now + KIT_MAX_SECONDS - 900)) KIT_NOGATE=0
    export ROUNDS="$KIT_ROUNDS" MAX="$KIT_MAXR"
fi
if [ "$DRY" = 1 ]; then
    export BIG=5000 MID=2000 ROUNDS=0 MAX=0 DRY_HEAP_MB="${KIT_DRY_HEAP_MB:-2048}"
fi
rm -f "$O/analysis.txt"
if [ "$STUDY" = smoke ]; then rm -rf -- "$O/native" "$O/jvm" "$O/PASS"; fi
printf '%s\n' "$KIT_SHA" >"$O/kit.sha256"
export OUT="$O" STATUS_FILE="$O/status.txt"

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

# the Python environments come from the uv cache; the network is used only if the cache does not hold them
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
HC=("${PLAINPY[@]}" "$HERE/hostcheck.py")

trap 'exit 143' TERM INT HUP

if [ "$DRY" != 1 ]; then
    free_gb="$(df -BG --output=avail "$HERE" | tail -n 1 | tr -dc '0-9')"
    avail_gb="$(awk '/^MemAvailable:/{printf "%d", $2 / 1048576}' /proc/meminfo)"
    if [ "$free_gb" -lt "$KIT_MIN_FREE_GB" ] || [ "$avail_gb" -lt "$KIT_MIN_AVAIL_GB" ]; then
        echo "too little room: ${free_gb} GB free disk (need $KIT_MIN_FREE_GB), ${avail_gb} GB available memory (need $KIT_MIN_AVAIL_GB)" >&2
        exit 2
    fi
    "${HC[@]}" noise-fresh >>"$O/env.txt" || {
        echo "the interference sampler laptop-noise.service has no fresh sample (see $O/env.txt)" >&2
        exit 2
    }
    "${HC[@]}" trees >>"$O/env.txt" || {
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
    "${HC[@]}" confined >>"$O/env.txt" || {
        echo "the desktop is not confined to cores 0-3: is desktop_cpus set in the Worker's worker.toml? (see $O/env.txt)" >&2
        exit 4
    }
    seconds="$KIT_MAX_SECONDS"
    if [ "$STUDY" = smoke ] && [ "$seconds" -gt "$KIT_SMOKE_SECONDS" ]; then seconds="$KIT_SMOKE_SECONDS"; fi
else
    seconds="${KIT_DRY_SECONDS:-3600}"
fi

printf 'bindings %s (engine %s, source commit %s): native %s tree %s | jvm %s tree %s\ncpus %s; python %s; heap: both packages the same explicit -Xmx%s (KIT_HEAP); sizes BIG=%s MID=%s rounds %s max %s\n' \
    "$KIT_VERSION" "$KIT_ENGINE_PREFIX" "$KIT_SOURCE_COMMIT" "$KIT_NATIVE_WHEEL_SHA256" "$KIT_NATIVE_TREE_SHA256" "$KIT_JVM_WHEEL_SHA256" "$KIT_JVM_TREE_SHA256" "$CPUS" "$KIT_PYTHON" "$KIT_HEAP" "${BIG:-1000000}" "${MID:-100000}" "$ROUNDS" "$MAX" >"$O/arms.txt"

rc=0
timeout --kill-after=30 "$seconds" bash "$HERE/drive.sh" 2>&1 | tee -a "$O/log.txt" || true
rc="${PIPESTATUS[0]}"
if [ "$DRY" != 1 ]; then "${HC[@]}" widened >>"$O/env.txt" || true; fi
npairs="$(bash "$HERE/plan.sh" list | wc -l)"
if [ "$rc" = 75 ] || [ "$rc" = 124 ]; then
    if [ "$NIGHT" -lt "$KIT_NIGHTS" ] && [ "$STUDY" != smoke ]; then
        printf 'finished %s rc 7\n' "$(date -Is)" >>"$O/env.txt"
        echo "PARTIAL: the time limit of the run came first; queue the next label of this study (OUT=main-n$((NIGHT + 1)))"
        exit 7
    fi
    [ "$STUDY" = smoke ] && rc=4 || rc=75
fi
if [ "$rc" != 0 ] && [ "$rc" != 75 ]; then
    printf 'finished %s rc %s\n' "$(date -Is)" "$rc" >>"$O/env.txt"
    exit "$rc"
fi
if [ "$STUDY" = smoke ]; then
    if "${HC[@]}" smokecheck "$O" "$npairs" "$(( (ROUNDS + 1) * 2 ))" | tee -a "$O/log.txt"; then
        printf '%s\n' "$KIT_SHA" >"$O/PASS"
        echo "rehearsal: passed"
        rc=0
    else
        echo "rehearsal: failed (see the lines above)"
        rc=4
    fi
else
    # the last declared run reads what is there (a partial result is scored too: its unfinished pairs are WEAK)
    score_rc=0
    SCORE_EXPECT="$npairs" "${PLAINPY[@]}" "$HERE/score.py" "$O" >"$O/score.out" 2>&1 || score_rc=$?
    cp -f "$O/ab-score.md" "$O/analysis.txt" 2>/dev/null || cp -f "$O/score.out" "$O/analysis.txt"
    touch "$O/final"
    if [ "$rc" = 75 ] || [ "$score_rc" != 0 ]; then rc=3; fi
fi
printf 'finished %s rc %s\n' "$(date -Is)" "$rc" >>"$O/env.txt"
rm -rf -- "${KIT_WORK/#\~/$HOME}"/work-* 2>/dev/null || true
if [ -f "$O/analysis.txt" ]; then cat "$O/analysis.txt"; fi
echo "exit $rc: report in $O/analysis.txt"
exit "$rc"
