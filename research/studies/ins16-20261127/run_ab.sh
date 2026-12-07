#!/usr/bin/env bash
# ins16: tiervec#16, merge by insertion against rebuild over successive merges (PREREG.md has the question, arms, figures, and rules).
# The mini's Worker starts this in the study folder as `bash ./run_ab.sh` with OUT=<label> in the environment; output goes to night.log. Labels:
#   smoke                    compare1, cell class bw_heavy. Every cell and arm once, 2 generations, on the real data. Never a result.
#   main100k, main100k-r2    compare1, cell class bw_heavy, no other lane job beside it. 100,000 base rows of dimension 768. The study.
# Everything is written below ./$OUT. A restarted job skips the runs it finished. $OUT/analysis.txt is written last.
# Exit: 0 read, 2 usage, a sum, a pin or an input is wrong, or INVALID, 3 WEAK, 4 a timed run failed, 5 not confined to the lane's cores,
# other: it broke.
# INS_DRYRUN=1 runs the orchestration and the report with a stand-in for the JVM and no host checks: it tests the kit and measures nothing.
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
main100k | main100k-r2) PHASE=main100k ;;
*)
    echo "OUT must be smoke, main100k or main100k-r2 (got '$OUT')" >&2
    exit 2
    ;;
esac
DRY="${INS_DRYRUN:-0}"
O="${INS_OUT_ROOT:-$HERE}/$OUT"

(cd "$HERE" && sha256sum --quiet -c SHA256SUMS) || {
    echo "the kit differs from SHA256SUMS: a partial copy or an edit" >&2
    exit 2
}

expand() { local part a b; for part in ${1//,/ }; do a=${part%-*}; b=${part#*-}; seq "$a" "$b"; done | tr '\n' ' '; }
allowed="$(sed -n 's/^Cpus_allowed_list:[[:space:]]*//p' /proc/self/status)"
lane="${HUMEM_HOST_LANE:-}"
cpus="${HUMEM_HOST_CPUS:-}"
mkdir -p "$O"
if [ "$DRY" != 1 ]; then
    if [ -z "$cpus" ] || [ "$(expand "$allowed")" != "$(expand "$cpus")" ] || [ "$(nproc)" != 2 ] || [ "$lane" != compare1 ]; then
        printf 'refused: Cpus_allowed_list=%s HUMEM_HOST_CPUS=%s HUMEM_HOST_LANE=%s nproc=%s; %s needs lane compare1 with 2 cpus\n' \
            "$allowed" "$cpus" "$lane" "$(nproc)" "$OUT" | tee "$O/REFUSED.txt" >&2
        exit 5
    fi
fi
export INS_JVM="$INS_JDK/bin/java" INS_CLASSES="$O/classes" INS_DATA_ROOT INS_GATE_C

{
    printf 'started %s\nhost %s\nkernel %s\nlabel %s\nphase %s\ndry %s\n' "$(date -Is)" "$(hostname)" "$(uname -srm)" "$OUT" "$PHASE" "$DRY"
    printf 'nproc %s\nCpus_allowed_list %s\n' "$(nproc)" "$allowed"
    printf 'HUMEM_HOST_LANE=%s HUMEM_HOST_CPUS=%s HUMEM_HOST_LANE_CLASS=%s HUMEM_HOST_CELL_CLASS=%s HUMEM_HOST_MEMORY_GB=%s\n' \
        "$lane" "$cpus" "${HUMEM_HOST_LANE_CLASS:-}" "${HUMEM_HOST_CELL_CLASS:-}" "${HUMEM_HOST_MEMORY_GB:-}"
    printf 'tiervec_commit %s\njdk_dir %s\n' "$INS_TIERVEC_COMMIT" "$INS_JDK"
    printf 'governor %s\nno_turbo %s\n' "$(cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor 2>/dev/null || echo unknown)" \
        "$(cat /sys/devices/system/cpu/intel_pstate/no_turbo 2>/dev/null || echo unknown)"
    grep -m1 'model name' /proc/cpuinfo
    printf 'uv %s\n' "$(uv --version)"
    printf 'kit sums:\n'
    cat "$HERE/SHA256SUMS"
} >"$O/env.txt"

if [ "$DRY" != 1 ]; then
    [ "$(cat /sys/devices/system/cpu/intel_pstate/no_turbo)" = 1 ] || { echo "turbo is on: the registration says turbo off" >&2; exit 2; }
    [ "$(cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor)" = powersave ] || { echo "the governor is not powersave" >&2; exit 2; }
    grep -qF "JAVA_RUNTIME_VERSION=\"$INS_JDK_RUNTIME\"" "$INS_JDK/release" || {
        echo "the JDK at $INS_JDK is missing or is not $INS_JDK_RUNTIME" >&2
        exit 2
    }
    for f in meta.properties vectors.f32 queries.f32 truth.i32; do
        [ -f "$INS_DATA_ROOT/real1m/$f" ] || { echo "missing input $INS_DATA_ROOT/real1m/$f" >&2; exit 2; }
    done
    grep -qx 'count=999000' "$INS_DATA_ROOT/real1m/meta.properties"
    grep -qx 'dim=768' "$INS_DATA_ROOT/real1m/meta.properties"
    (cd "$INS_DATA_ROOT" && sha256sum --quiet -c "$HERE/data.sha256") || { echo "the data differs from data.sha256" >&2; exit 2; }
    { printf 'data:\n'; cat "$HERE/data.sha256"; "$INS_JVM" -version 2>&1; } >>"$O/env.txt"
    # compile the pinned sources (untimed), the way the CI of the repository does
    rm -rf "$O/classes"
    mkdir -p "$O/classes"
    find "$HERE/src/main" "$HERE/src/bench/java" -name '*.java' | LC_ALL=C sort >"$O/sources.txt"
    "$INS_JDK/bin/javac" -d "$O/classes" --add-modules jdk.incubator.vector @"$O/sources.txt" >"$O/javac.log" 2>&1 || { cat "$O/javac.log" >&2; exit 2; }
fi

rc=0
uv run --no-project --python 3.12 python -I -B "$HERE/study.py" "$PHASE" "$O" 2>&1 | tee -a "$O/log.txt" || rc=${PIPESTATUS[0]}
printf 'finished %s rc %s\n' "$(date -Is)" "$rc" >>"$O/env.txt"
exit "$rc"
