#!/usr/bin/env bash
# night1-hdb96: the timed study of the humemdb-cypher overhead harness (humemai/humemdb#96), on one laptop compare lane.
# The Worker starts this in the study folder as `bash ./run_ab.sh` with OUT=<label>; output goes to night.log. Labels:
#   smoke   the harness binary on the -tiny parts, one repetition and its A/A, budget 100 ms. A setup check, never a result.
#   main    bench/overhead/study.sh with 10 repetitions plus the A/A arm (the rules of docs/research/cypher-overhead.md,
#           "Timed study", written before any timed run), then report.py --study: end to end first, then its parts.
# The checkout is pinned (config.env N1_COMMIT, a detached worktree) and prebuilt (N1_TARGET): study.sh's own
# `cargo build --locked` is then a fingerprint check, offline.
# Exit: 0 done (analysis.txt written), 2 usage, a sum, a pin or the setup is wrong, 4 a part or the report failed,
# 5 not confined to the lane's cores, other: it broke.
# N1_DRYRUN=1 skips the lane check (N1_OUT_ROOT holds the output): it tests the kit and measures nothing.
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
DRY="${N1_DRYRUN:-0}"
O="$HERE/$OUT"
[ "$DRY" != 1 ] || O="${N1_OUT_ROOT:?a dry run needs N1_OUT_ROOT}/$OUT"
mkdir -p "$O"

(cd "$HERE" && sha256sum --quiet -c SHA256SUMS) || {
    echo "the kit differs from SHA256SUMS: a partial copy or an edit" >&2
    exit 2
}
[ "$(git -C "$N1_TREE" rev-parse HEAD)" = "$N1_COMMIT" ] || {
    echo "$N1_TREE is not at $N1_COMMIT" >&2
    exit 2
}
[ -z "$(git -C "$N1_TREE" status --porcelain)" ] || {
    echo "$N1_TREE has local changes" >&2
    exit 2
}
bin="$N1_TARGET/release/humemdb-overhead"
[ -x "$bin" ] || {
    echo "no prebuilt $bin" >&2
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
    printf 'humemdb %s\nbinary sha256 %s\n' "$N1_COMMIT" "$(sha256sum "$bin" | cut -d' ' -f1)"
    printf 'governor %s\nno_turbo %s\npkg_temp_milli_c %s\n' \
        "$(cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor 2>/dev/null || echo unknown)" \
        "$(cat /sys/devices/system/cpu/intel_pstate/no_turbo 2>/dev/null || echo unknown)" "$(pkg_temp)"
    grep -m1 'model name' /proc/cpuinfo
    printf 'kit sums:\n'
    cat "$HERE/SHA256SUMS"
} >>"$O/env.txt"

report="$N1_TREE/docs/research/experiments/overhead/report.py"
py=(uv run --no-project --python 3.12 python -I -B)
rc=0
if [ "$OUT" = smoke ]; then
    mkdir -p "$O/rep-1" "$O/aa-1"
    for p in tpch-tiny ldbc-tiny labels-tiny; do
        "$bin" --part "$p" --out "$O/rep-1/$p.jsonl" --budget-ms 100 --commit "$N1_COMMIT" --dir "$O" || rc=4
        "$bin" --part "$p" --out "$O/aa-1/$p.jsonl" --budget-ms 100 --commit "$N1_COMMIT" --dir "$O" --aa 1 || rc=4
    done
else
    CARGO_TARGET_DIR="$N1_TARGET" CARGO_NET_OFFLINE=true bash "$N1_TREE/bench/overhead/study.sh" "$O" "${N1_REPS:-10}" 2>&1 | tee -a "$O/log.txt" || rc=${PIPESTATUS[0]}
fi
if [ "$rc" = 0 ]; then
    {
        printf 'humemdb#96 overhead study, label %s, humemdb %s, lane %s cpus %s\n\n' "$OUT" "$N1_COMMIT" "$lane" "$cpus"
        printf '## The study (compiled against hand-written)\n\n'
        "${py[@]}" "$report" --study "$O"/rep-*
        printf '\n\n## The A/A arm (hand-written on both sides: every interval must contain 1)\n\n'
        "${py[@]}" "$report" --study "$O"/aa-*
        printf '\n'
    } >"$O/analysis.txt.new" && mv "$O/analysis.txt.new" "$O/analysis.txt" || rc=4
fi
printf 'finished %s rc %s pkg_temp_milli_c %s\n' "$(date -Is)" "$rc" "$(pkg_temp)" >>"$O/env.txt"
exit "$rc"
