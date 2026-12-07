#!/usr/bin/env bash
# REMOVE WHEN: datastax/jvector#771 is closed and the figures of this study are posted there (or the reply is dropped).
# jv771-pr866: does jvector PR 866 (native bulk scoring, two targets per downcall) bring the native provider level with Panama on AVX2
# (datastax/jvector#771)? Arms A main Panama, B PR 866 native, C main native (the gap of the first study), Z = A again; JvBench (JvRepro plus search) at 128-d and 768-d and the JMH per-call benchmark. Rules: README.md,
# applied by analyze.py. Built and pinned by pin.sh.
# The laptop's Worker starts this in the study folder as `bash ./run_ab.sh` with OUT=<label> in the environment; output goes to night.log.
#   smoke    one round at the smallest sizes: a set-up check, never a result
#   main     the study; main-r2 the one unchanged rerun the rules allow when a figure is not read
# Lane: compare1 (6,7) with no cell class, so the Worker keeps compare2 waiting while it runs (humem-ops #604). Every JVM is a child
# of this script and runs on the lane's two cpus inside the unit (so the unit's memory cap reaches it).
# One timed study at a time: the run takes ~/build-scratch/laptop-timed.lock exclusively (agents' heavy builds take it shared), then
# refuses unless the laptop Worker reports every other lane idle and no other job running (lanes_idle.py; lanes-start.txt).
# Everything is written below ./$OUT; a restarted job keeps the finished units. $OUT/analysis.txt is written last.
# Exit: 0 every figure read (smoke: passed; the outcome line of analysis.txt says what it found), 2 usage, a sum, a pin or an input is
# wrong, 3 a figure not read, 4 a run failed a check, 5 not confined to a lane of 2 cpus, 6 another timed study or job runs (or the lane
# state cannot be read).
# JV_DRYRUN=1 skips the lane confinement, the lane check's refusal, the timed lock and the temperature gate, and runs the smoke sizes
# on the cpus it is started on into $JV_OUT_ROOT/$OUT: it tests the kit and measures nothing. It is for use through the build wrapper
# with taskset on two cpus.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$HERE"
export PATH="$HOME/.local/bin:$PATH"
set -a
# shellcheck source=config.env
. "$HERE/config.env"
set +a

OUT="${OUT:-}"
case "$OUT" in
smoke) PHASE=smoke ;;
main | main-r2) PHASE=main ;;
*)
    echo "OUT must be smoke, main or main-r2 (got '$OUT')" >&2
    exit 2
    ;;
esac
DRY="${JV_DRYRUN:-0}"
O="$HERE/$OUT"
if [ "$DRY" = 1 ]; then
    O="${JV_OUT_ROOT:?a dry run needs JV_OUT_ROOT}/$OUT"
    PHASE=dry
fi
mkdir -p "$O"

(cd "$HERE" && sha256sum --quiet -c SHA256SUMS) || {
    echo "the kit differs from SHA256SUMS: a partial copy or an edit" >&2
    exit 2
}

expand() { local part a b; for part in ${1//,/ }; do a=${part%-*}; b=${part#*-}; seq "$a" "$b"; done | tr '\n' ' '; }
allowed="$(sed -n 's/^Cpus_allowed_list:[[:space:]]*//p' /proc/self/status)"
lane="${HUMEM_HOST_LANE:-}"
cpus="${HUMEM_HOST_CPUS:-}"
if [ "$DRY" != 1 ]; then
    if [ -z "$cpus" ] || [ "$(expand "$allowed")" != "$(expand "$cpus")" ] || [ "$(nproc)" != 2 ]; then
        printf 'refused: Cpus_allowed_list=%s HUMEM_HOST_CPUS=%s HUMEM_HOST_LANE=%s nproc=%s; %s needs a lane of 2 cpus\n' \
            "$allowed" "$cpus" "$lane" "$(nproc)" "$OUT" | tee "$O/REFUSED.txt" >&2
        exit 5
    fi
fi

# --- one timed study at a time (the block of night3-tv298w-java-20261201) ---
throttle() {
    local c d
    for c in $(expand "${cpus:-$allowed}"); do
        d=/sys/devices/system/cpu/cpu$c/thermal_throttle
        printf 'throttle %s cpu%s core %s package %s core_ms %s package_ms %s\n' "$1" "$c" \
            "$(cat "$d/core_throttle_count" 2>/dev/null || echo unknown)" "$(cat "$d/package_throttle_count" 2>/dev/null || echo unknown)" \
            "$(cat "$d/core_throttle_total_time_ms" 2>/dev/null || echo unknown)" "$(cat "$d/package_throttle_total_time_ms" 2>/dev/null || echo unknown)"
    done
}
# the owner's editor and browser are confined to cores 0-3 by the transient unit desktop-confine (started by bench/confine_while_timed.sh,
# never by this script); recorded only
confine() {
    printf 'desktop-confine %s at %s: %s\n' "$1" "$(date -u +%FT%TZ)" "$(systemctl --user is-active desktop-confine.service 2>/dev/null || true)"
}
lanes_check() {
    local units
    units="$(systemctl --user list-units --state=active --no-legend --plain 'humem-job-*' 2>/dev/null | awk '{print $1}' | tr '\n' ' ')"
    printf 'lane check %s at %s, lane %s, unit %s\n' "$1" "$(date -u +%FT%TZ)" "${lane:-none}" "${HUMEMOPS_JOB:-none}"
    # shellcheck disable=SC2086
    (cd "$HOME/.local/share/controlplane/app/current" && UV_NO_SYNC=1 UV_NO_DEV=1 uv run controlplane worker status --json) |
        uv run --no-project python -I "$HERE/lanes_idle.py" "$lane" "${HUMEMOPS_JOB:-}" $units
}
if [ "$DRY" != 1 ]; then
    exec 9>>"$HOME/build-scratch/laptop-timed.lock"
    flock -w 1800 9 || {
        echo "refused: $HOME/build-scratch/laptop-timed.lock stayed held for 30 minutes (another timed study or a heavy build)" | tee "$O/REFUSED.txt" >&2
        exit 6
    }
fi
lrc=0
lanes_check start >"$O/lanes-start.txt" 2>&1 || lrc=$?
if [ "$lrc" != 0 ]; then
    if [ "$DRY" != 1 ]; then
        { printf 'refused: one timed study at a time, and the lane check answered %s:\n' "$lrc"; cat "$O/lanes-start.txt"; } | tee "$O/REFUSED.txt" >&2
        exit 6
    fi
    printf 'dry run: the lane check answered %s (a real run would refuse here), see lanes-start.txt\n' "$lrc" >>"$O/env.txt"
fi
# --- end of the block ---

# the inputs: every jar, class, data and JDK file pin.sh wrote, checked file by file; nothing else in those trees
(cd "$JV_W" && sha256sum --quiet -c "$HERE/artifacts.sha256") || { echo "a file in $JV_W differs from artifacts.sha256" >&2; exit 2; }
[ "$(cd "$JV_W" && find dist classes data -type f | wc -l)" = "$(grep -cvE '  jdk25/' "$HERE/artifacts.sha256")" ] ||
    { echo "$JV_W holds files that artifacts.sha256 does not list" >&2; exit 2; }
grep -qF "JAVA_RUNTIME_VERSION=\"$JV_RUNTIME\"" "$JV_W/jdk25/release" || { echo "$JV_W/jdk25 is not $JV_RUNTIME" >&2; exit 2; }
# the pair rules need the laptop's noise sampler: a sample of the last two minutes
if [ "$DRY" != 1 ]; then
    last="$(tail -n 1 "$HOME/build-scratch/laptop_noise.jsonl" 2>/dev/null | sed -n 's/^{"ts": \([0-9]*\).*/\1/p')"
    [ -n "$last" ] && [ $(($(date +%s) - last)) -lt 120 ] || { echo "the noise sampler writes no ~/build-scratch/laptop_noise.jsonl: start it, then queue again" >&2; exit 2; }
fi

pkg_temp() { local z; for z in /sys/class/thermal/thermal_zone*; do [ "$(cat "$z/type")" = x86_pkg_temp ] && { echo $(($(cat "$z/temp") / 1000)); return; }; done; echo NA; }
{
    printf 'started %s\nhost %s\nkernel %s\nlabel %s\nphase %s\ndry %s\n' "$(date -Is)" "$(hostname)" "$(uname -srm)" "$OUT" "$PHASE" "$DRY"
    printf 'nproc %s\nCpus_allowed_list %s\n' "$(nproc)" "$allowed"
    printf 'cpu_core %s\ncpu_atom %s\n' "$(cat /sys/devices/cpu_core/cpus 2>/dev/null || echo unknown)" "$(cat /sys/devices/cpu_atom/cpus 2>/dev/null || echo unknown)"
    printf 'HUMEM_HOST_LANE=%s HUMEM_HOST_CPUS=%s HUMEM_HOST_LANE_CLASS=%s HUMEM_HOST_CELL_CLASS=%s HUMEM_HOST_MEMORY_GB=%s NIGHT_DEADLINE=%s\n' \
        "$lane" "$cpus" "${HUMEM_HOST_LANE_CLASS:-}" "${HUMEM_HOST_CELL_CLASS:-}" "${HUMEM_HOST_MEMORY_GB:-}" "${NIGHT_DEADLINE:-}"
    printf 'governor %s\nno_turbo %s\npkg_c %s\n' "$(cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor 2>/dev/null || echo unknown)" \
        "$(cat /sys/devices/system/cpu/intel_pstate/no_turbo 2>/dev/null || echo unknown)" "$(pkg_temp)"
    for c in $(expand "${cpus:-$allowed}"); do
        printf 'cpu%s max_freq %s\n' "$c" "$(cat /sys/devices/system/cpu/cpu"$c"/cpufreq/cpuinfo_max_freq 2>/dev/null || echo unknown)"
    done
    printf 'power_online %s\n' "$(cat /sys/class/power_supply/A*/online 2>/dev/null | tr '\n' ' ')"
    grep -m1 'model name' /proc/cpuinfo
    printf 'uv %s\n' "$(uv --version)"
    "$JV_W/jdk25/bin/java" -version 2>&1
    cat "$HERE/BUILD-INFO.txt"
    printf 'kit sums:\n'
    cat "$HERE/SHA256SUMS"
    confine start
    throttle start
} >>"$O/env.txt"

rc=0
uv run --no-project --python 3.12 python -I -B "$HERE/study.py" "$PHASE" "$O" 2>&1 | tee -a "$O/log.txt" || rc=${PIPESTATUS[0]}
throttle end >>"$O/env.txt"
confine end >>"$O/env.txt"
lanes_check end >"$O/lanes-end.txt" 2>&1 || true
printf 'finished %s rc %s pkg_c %s\n' "$(date -Is)" "$rc" "$(pkg_temp)" >>"$O/env.txt"
grep -m1 -e '^outcome' -e 'PASSED' -e 'FAILED' -e '^STOPPED' "$O/analysis.txt" || true
exit "$rc"
