# Sourced by run_ab.sh (HERE, OUT, O, DRY set): kit sums, lane confinement, one timed study at a time, env.txt, throttle.
# The block of the night kits of 2026-12-01. Exit: 2 sums, 5 not confined to a compare lane, 6 another study or job.
(cd "$HERE" && sha256sum --quiet -c SHA256SUMS) || {
    echo "the kit differs from SHA256SUMS: a partial copy or an edit" >&2
    exit 2
}
mkdir -p "$O"
expand() { local part a b; for part in ${1//,/ }; do a=${part%-*}; b=${part#*-}; seq "$a" "$b"; done | tr '\n' ' '; }
allowed="$(sed -n 's/^Cpus_allowed_list:[[:space:]]*//p' /proc/self/status)"
lane="${HUMEM_HOST_LANE:-}"
cpus="${HUMEM_HOST_CPUS:-}"
if [ "$DRY" != 1 ]; then
    if [ -z "$cpus" ] || [ "$(expand "$allowed")" != "$(expand "$cpus")" ] || [ "$(nproc)" != 2 ]; then
        printf 'refused: Cpus_allowed_list=%s HUMEM_HOST_CPUS=%s HUMEM_HOST_LANE=%s nproc=%s; %s needs a compare lane with 2 cpus\n' \
            "$allowed" "$cpus" "$lane" "$(nproc)" "$OUT" | tee "$O/REFUSED.txt" >&2
        exit 5
    fi
fi
throttle() {
    local c d
    for c in $(expand "${cpus:-$allowed}"); do
        d=/sys/devices/system/cpu/cpu$c/thermal_throttle
        printf 'throttle %s cpu%s core %s package %s core_ms %s package_ms %s\n' "$1" "$c" \
            "$(cat "$d/core_throttle_count" 2>/dev/null || echo unknown)" "$(cat "$d/package_throttle_count" 2>/dev/null || echo unknown)" \
            "$(cat "$d/core_throttle_total_time_ms" 2>/dev/null || echo unknown)" "$(cat "$d/package_throttle_total_time_ms" 2>/dev/null || echo unknown)"
    done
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
if [ "$lrc" != 0 ] && [ "$DRY" != 1 ]; then
    { printf 'refused: one timed study at a time, and the lane check answered %s:\n' "$lrc"; cat "$O/lanes-start.txt"; } | tee "$O/REFUSED.txt" >&2
    exit 6
fi
{
    printf 'started %s\nhost %s\nkernel %s\nlabel %s\ndry %s\n' "$(date -Is)" "$(hostname)" "$(uname -srm)" "$OUT" "$DRY"
    printf 'nproc %s\nCpus_allowed_list %s\n' "$(nproc)" "$allowed"
    printf 'HUMEM_HOST_LANE=%s HUMEM_HOST_CPUS=%s HUMEM_HOST_LANE_CLASS=%s HUMEM_HOST_CELL_CLASS=%s\n' \
        "$lane" "$cpus" "${HUMEM_HOST_LANE_CLASS:-}" "${HUMEM_HOST_CELL_CLASS:-}"
    printf 'governor %s\nno_turbo %s\n' "$(cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor 2>/dev/null || echo unknown)" \
        "$(cat /sys/devices/system/cpu/intel_pstate/no_turbo 2>/dev/null || echo unknown)"
    grep -m1 'model name' /proc/cpuinfo
    printf 'config:\n'; cat "$HERE/config.env"; printf 'kit sums:\n'; cat "$HERE/SHA256SUMS"
    throttle start
} >>"$O/env.txt"
