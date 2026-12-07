#!/usr/bin/env bash
# night1-hdb22 r2: the DuckDB timed study of humemai/humemdb #22 and #11, that is
# docs/research/experiments/duckdb/timed_study.sh at the commit pinned in config.env, on the laptop lane compare1
# (queued with no cell class, so the Worker keeps compare2 waiting while it runs, #604 in humem-ops).
# Why r2: the first kit (night1-hdb22-duckdb-20261201) crashed in the second oracle repetition, because the probe table
# of the first one stayed in the files (DuckDB's primary key refused id 1); the pinned commit gives every arm a fresh
# copy of the data. And it ran beside the hdb96 study on the other lane, which throttled the package.
# The Worker starts it here as `bash ./run_ab.sh` with OUT=<label> in the environment; output goes to night.log. Labels:
#   smoke   SF 0.01, 10,000 memory rows and persons, one repetition of every arm: a setup check, never a result.
#   main    SF 1, one million rows, 5 repetitions of the oracle and attach arms and 5 of the copy and freshness arms
#           (5, not the study's default 3, because the rules ask 5 or more for a claim between 1.3 and 2 times).
#           Expected about 1.7 hours on two laptop cores (CI timings scaled to 2 threads), at most 3.
# DuckDB runs with 2 threads (the lane has two cores) and a 3 GB memory limit, so every DuckDB figure is a
# two-thread figure and says nothing about scaling to more cores. The data is built inside the run (about one minute
# and up to 4 GB at SF1 on CI) because the load time is one of the figures.
# One timed study at a time: the run takes ~/build-scratch/laptop-timed.lock exclusively (agents' heavy builds take it
# shared), then refuses unless the laptop Worker reports every other lane idle and no other job running
# (lanes_idle.py; lanes-start.txt). Throttle counters of the lane's cpus go to env.txt at the start and the end.
# Everything is written below ./$OUT/study. A restarted job starts the study over and keeps the earlier attempt.
# Exit: 0 done, 2 usage, a sum or a pin is wrong, 5 not confined to the lane's cores, 6 another timed study or job
# runs (or the lane state cannot be read), other: the study broke.
# N1_DRYRUN=1 with N1_OUT_ROOT runs it without the lane check's refusal and the timed lock (a test of the kit, never a
# measurement): the lane check still runs and its answer is recorded.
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
smoke) ARGS=(0.01 10000 1 1) ;;
main) ARGS=(1 1000000 5 5) ;;
*)
    echo "OUT must be smoke or main (got '$OUT')" >&2
    exit 2
    ;;
esac
DRY="${N1_DRYRUN:-0}"
O="$HERE/$OUT"
[ "$DRY" != 1 ] || O="${N1_OUT_ROOT:?a dry run needs N1_OUT_ROOT}/$OUT"

(cd "$HERE" && sha256sum --quiet -c SHA256SUMS) || {
    echo "the kit differs from SHA256SUMS: a partial copy or an edit" >&2
    exit 2
}
head="$(git -C "$N1_CHECKOUT" rev-parse HEAD)"
if [ "$head" != "$N1_COMMIT" ] || [ -n "$(git -C "$N1_CHECKOUT" status --porcelain)" ]; then
    echo "the checkout $N1_CHECKOUT is at $head or has changes; the kit is pinned to $N1_COMMIT" >&2
    exit 2
fi

expand() { local part a b; for part in ${1//,/ }; do a=${part%-*}; b=${part#*-}; seq "$a" "$b"; done | tr '\n' ' '; }
allowed="$(sed -n 's/^Cpus_allowed_list:[[:space:]]*//p' /proc/self/status)"
lane="${HUMEM_HOST_LANE:-}"
cpus="${HUMEM_HOST_CPUS:-}"
mkdir -p "$O"
if [ "$DRY" != 1 ]; then
    if [ -z "$cpus" ] || [ "$(expand "$allowed")" != "$(expand "$cpus")" ] || [ "$(nproc)" != 2 ]; then
        printf 'refused: Cpus_allowed_list=%s HUMEM_HOST_CPUS=%s HUMEM_HOST_LANE=%s nproc=%s; %s needs a lane of 2 cpus that pins it\n' \
            "$allowed" "$cpus" "$lane" "$(nproc)" "$OUT" | tee "$O/REFUSED.txt" >&2
        exit 5
    fi
fi

# --- one timed study at a time (the same block in every night1 r2 kit) ---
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

export HUMEMDB_DUCKDB_THREADS=2 HUMEMDB_DUCKDB_MEMORY=3GB
{
    printf 'started %s\nhost %s\nkernel %s\nlabel %s\ndry %s\n' "$(date -Is)" "$(hostname)" "$(uname -srm)" "$OUT" "$DRY"
    printf 'nproc %s\nCpus_allowed_list %s\n' "$(nproc)" "$allowed"
    printf 'HUMEM_HOST_LANE=%s HUMEM_HOST_CPUS=%s HUMEM_HOST_LANE_CLASS=%s HUMEM_HOST_CELL_CLASS=%s HUMEM_HOST_MEMORY_GB=%s\n' \
        "$lane" "$cpus" "${HUMEM_HOST_LANE_CLASS:-}" "${HUMEM_HOST_CELL_CLASS:-}" "${HUMEM_HOST_MEMORY_GB:-}"
    printf 'HUMEMDB_DUCKDB_THREADS=%s HUMEMDB_DUCKDB_MEMORY=%s\n' "$HUMEMDB_DUCKDB_THREADS" "$HUMEMDB_DUCKDB_MEMORY"
    printf 'humemdb %s (%s)\nargs %s\n' "$head" "$N1_CHECKOUT" "${ARGS[*]}"
    printf 'governor %s\nno_turbo %s\n' "$(cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor 2>/dev/null || echo unknown)" \
        "$(cat /sys/devices/system/cpu/intel_pstate/no_turbo 2>/dev/null || echo unknown)"
    grep -m1 'model name' /proc/cpuinfo
    printf 'uv %s\n' "$(uv --version)"
    printf 'kit sums:\n'
    cat "$HERE/SHA256SUMS"
    throttle start
} >>"$O/env.txt"

study="$O/study"
[ ! -e "$study" ] || mv "$study" "$study.prev-$(date +%Y%m%dT%H%M%S)"
work="$N1_WORK/$OUT"
rm -rf "$work" "$work.pristine"
mkdir -p "$N1_WORK"
rc=0
bash "$N1_CHECKOUT/docs/research/experiments/duckdb/timed_study.sh" "$work" "$study" "${ARGS[@]}" 2>&1 | tee -a "$O/log.txt" || rc=${PIPESTATUS[0]}
rm -rf "$work" "$work.pristine"
throttle end >>"$O/env.txt"
lanes_check end >"$O/lanes-end.txt" 2>&1 || true
printf 'finished %s rc %s\n' "$(date -Is)" "$rc" >>"$O/env.txt"
exit "$rc"
