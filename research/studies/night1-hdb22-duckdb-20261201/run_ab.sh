#!/usr/bin/env bash
# night1-hdb22: the DuckDB timed study of humemai/humemdb #22 and #11, that is
# docs/research/experiments/duckdb/timed_study.sh at the commit pinned in config.env, on a laptop compare lane
# (queued for compare2, cores 10,11, cell class compute) through the Humem Tower queue.
# The Worker starts it here as `bash ./run_ab.sh` with OUT=<label> in the environment; output goes to night.log. Labels:
#   smoke   SF 0.01, 10,000 memory rows and persons, one repetition of every arm: a setup check, never a result.
#   main    SF 1, one million rows, 5 repetitions of the oracle and attach arms and 5 of the copy and freshness arms
#           (the freshness arms: catch up before each analytical query, and apply in the background once a second;
#           5, not the study's default 3, because the rules ask 5 or more for a claim between 1.3 and 2 times).
#           Expected about 1.7 hours on two laptop cores (CI timings scaled to 2 threads), at most 3.
# DuckDB runs with 2 threads (the lane has two cores) and a 3 GB memory limit, so every DuckDB figure is a
# two-thread figure and says nothing about scaling to more cores. The data is built inside the run (about one minute
# and up to 4 GB at SF1 on CI) because the load time is one of the figures.
# Everything is written below ./$OUT/study. A restarted job starts the study over and keeps the earlier attempt.
# Exit: 0 done, 2 usage, a sum or a pin is wrong, 5 not confined to the lane's cores, other: the study broke.
# N1_DRYRUN=1 with N1_OUT_ROOT runs it without the lane check (a test of the kit, never a measurement).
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
} >>"$O/env.txt"

study="$O/study"
[ ! -e "$study" ] || mv "$study" "$study.prev-$(date +%Y%m%dT%H%M%S)"
work="$N1_WORK/$OUT"
rm -rf "$work" "$work.pristine"
mkdir -p "$N1_WORK"
rc=0
bash "$N1_CHECKOUT/docs/research/experiments/duckdb/timed_study.sh" "$work" "$study" "${ARGS[@]}" 2>&1 | tee -a "$O/log.txt" || rc=${PIPESTATUS[0]}
rm -rf "$work" "$work.pristine"
printf 'finished %s rc %s\n' "$(date -Is)" "$rc" >>"$O/env.txt"
exit "$rc"
