#!/usr/bin/env bash
# night3-hdb131: the timed study of the humemdb-cypher overhead harness with a cold and a warm cache (humemai/humemdb#131,
# #96), on one laptop compare lane.
# The Worker starts this in the study folder as `bash ./run_ab.sh` with OUT=<label>; output goes to night.log. Labels:
#   smoke   bench/overhead/study.sh on the -tiny parts, one repetition of every arm, budget 100 ms, then report.py --timed.
#           A setup check, never a result.
#   main    bench/overhead/study.sh with 10 repetitions: the cold arm (rep-N), the A/A arm (aa-N), and the warm arm
#           (warm-N, the compiled side through the Database API's cypher() with its cache warmed), by the rules of
#           docs/research/cypher-overhead.md, "Timed study", written before any timed run. Then report.py --timed:
#           the note's study section (analysis.txt) and the issue summary (comment.md), cold and warm side by side.
# The checkout is pinned (config.env N3_COMMIT, a detached worktree) and prebuilt (N3_TARGET, by pin.sh): study.sh's
# own `cargo build --locked` is then a fingerprint check, offline. The cold and A/A arms are those of the r2 run of
# 2026-12-01 (night1-hdb96-overhead-20261201-r2), so their figures stay comparable with it.
# Queued on compare1 with no cell class, so the Worker keeps compare2 waiting while it runs (#604 in humem-ops).
# Time: about 0.6 hours. The r2 run took 28 minutes for the cold and A/A arms; in a one-repetition dry run on cores
# 12-15 the arms took 2.62, 0.29 and 0.56 minutes, so the warm arm adds about a fifth. At most 1.25 hours, with the
# 30-minute wait for the timed lock.
# One timed study at a time: the run takes ~/build-scratch/laptop-timed.lock exclusively (agents' heavy builds take it
# shared), then refuses unless the laptop Worker reports every other lane idle and no other job running
# (lanes_idle.py; lanes-start.txt). Throttle counters of the lane's cpus go to env.txt at the start and the end.
# Exit: 0 done (analysis.txt written), 2 usage, a sum, a pin or the setup is wrong, 4 a part or the report failed
# (a warm timed call that misses the cache fails its part), 5 not confined to the lane's cores, 6 another timed study
# or job runs (or the lane state cannot be read), other: it broke.
# N3_DRYRUN=1 skips the lane confinement, the lane check's refusal and the timed lock (N3_OUT_ROOT holds the output):
# it tests the kit and measures nothing; the lane check still runs and its answer is recorded. N3_REPS overrides 10.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$HERE"
export PATH="$HOME/.cargo/bin:$HOME/.local/bin:$PATH"
set -a
# shellcheck source=config.env
. "$HERE/config.env"
set +a

OUT="${OUT:-}"
case "$OUT" in
smoke | main) ;;
*)
    echo "OUT must be smoke or main (got '$OUT')" >&2
    exit 2
    ;;
esac
DRY="${N3_DRYRUN:-0}"
O="$HERE/$OUT"
[ "$DRY" != 1 ] || O="${N3_OUT_ROOT:?a dry run needs N3_OUT_ROOT}/$OUT"
mkdir -p "$O"

(cd "$HERE" && sha256sum --quiet -c SHA256SUMS) || {
    echo "the kit differs from SHA256SUMS: a partial copy or an edit" >&2
    exit 2
}
[ "$(git -C "$N3_TREE" rev-parse HEAD)" = "$N3_COMMIT" ] || {
    echo "$N3_TREE is not at $N3_COMMIT" >&2
    exit 2
}
[ -z "$(git -C "$N3_TREE" status --porcelain)" ] || {
    echo "$N3_TREE has local changes" >&2
    exit 2
}
bin="$N3_TARGET/release/humemdb-overhead"
[ -x "$bin" ] || {
    echo "no prebuilt $bin" >&2
    exit 2
}
grep -q -- '--warm' "$N3_TREE/bench/overhead/study.sh" || {
    echo "$N3_TREE/bench/overhead/study.sh has no warm arm (#131): wrong pin" >&2
    exit 2
}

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

# --- one timed study at a time (the same block as the night1 r2 kits) ---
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
if [ "$lrc" != 0 ]; then
    if [ "$DRY" != 1 ]; then
        { printf 'refused: one timed study at a time, and the lane check answered %s:\n' "$lrc"; cat "$O/lanes-start.txt"; } | tee "$O/REFUSED.txt" >&2
        exit 6
    fi
    printf 'dry run: the lane check answered %s (a real run would refuse here), see lanes-start.txt\n' "$lrc" >>"$O/env.txt"
fi
# --- end of the block ---

pkg_temp() {
    local z
    for z in /sys/class/thermal/thermal_zone*; do
        [ "$(cat "$z/type" 2>/dev/null)" = x86_pkg_temp ] && { cat "$z/temp"; return; }
    done
    echo unknown
}
{
    printf 'started %s\nhost %s\nkernel %s\nlabel %s\ndry %s\n' "$(date -Is)" "$(hostname)" "$(uname -srm)" "$OUT" "$DRY"
    printf 'nproc %s\nCpus_allowed_list %s\n' "$(nproc)" "$allowed"
    printf 'HUMEM_HOST_LANE=%s HUMEM_HOST_CPUS=%s HUMEM_HOST_LANE_CLASS=%s HUMEM_HOST_CELL_CLASS=%s HUMEM_HOST_MEMORY_GB=%s\n' \
        "$lane" "$cpus" "${HUMEM_HOST_LANE_CLASS:-}" "${HUMEM_HOST_CELL_CLASS:-}" "${HUMEM_HOST_MEMORY_GB:-}"
    printf 'humemdb %s\nbinary sha256 %s\n' "$N3_COMMIT" "$(sha256sum "$bin" | cut -d' ' -f1)"
    printf 'governor %s\nno_turbo %s\npkg_temp_milli_c %s\n' \
        "$(cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor 2>/dev/null || echo unknown)" \
        "$(cat /sys/devices/system/cpu/intel_pstate/no_turbo 2>/dev/null || echo unknown)" "$(pkg_temp)"
    grep -m1 'model name' /proc/cpuinfo
    printf 'kit sums:\n'
    cat "$HERE/SHA256SUMS"
    throttle start
} >>"$O/env.txt"

report="$N3_TREE/docs/research/experiments/overhead/report.py"
py=(uv run --no-project --python 3.12 python -I -B)
rc=0
if [ "$OUT" = smoke ]; then
    export OVERHEAD_PARTS="conformance tpch-tiny ldbc-tiny labels-tiny" OVERHEAD_AA_PARTS="tpch-tiny ldbc-tiny" OVERHEAD_BUDGET_MS=100
    reps=1
else
    unset OVERHEAD_PARTS OVERHEAD_AA_PARTS OVERHEAD_BUDGET_MS
    reps="${N3_REPS:-10}"
fi
CARGO_TARGET_DIR="$N3_TARGET" CARGO_NET_OFFLINE=true bash "$N3_TREE/bench/overhead/study.sh" "$O" "$reps" 2>&1 | tee -a "$O/log.txt" || rc=${PIPESTATUS[0]}
[ "$rc" = 0 ] || rc=4
if [ "$rc" = 0 ]; then
    {
        printf 'humemdb#131 overhead study, cold and warm, label %s, humemdb %s, lane %s cpus %s\n\n' "$OUT" "$N3_COMMIT" "$lane" "$cpus"
        "${py[@]}" "$report" --timed "$O" --comment "$O/comment.md.new"
        "${py[@]}" "$report" --timed "$O"
        printf '\n'
    } >"$O/analysis.txt.new" && mv "$O/comment.md.new" "$O/comment.md" && mv "$O/analysis.txt.new" "$O/analysis.txt" || rc=4
fi
throttle end >>"$O/env.txt"
lanes_check end >"$O/lanes-end.txt" 2>&1 || true
printf 'finished %s rc %s pkg_temp_milli_c %s\n' "$(date -Is)" "$rc" "$(pkg_temp)" >>"$O/env.txt"
exit "$rc"
