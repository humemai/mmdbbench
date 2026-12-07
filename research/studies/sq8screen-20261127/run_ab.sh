#!/usr/bin/env bash
# sq8screen: tiervec#72, SQ8 against float32 on the graph tier (PREREG.md has the question, cells, figures, and rules).
# The mini's Worker starts this in the study folder as `bash ./run_ab.sh` with OUT=<label> in the environment; output goes to night.log. Labels:
#   smoke                    solo. Every 100k cell once per arm and one native pair at 1M. Never a result.
#   main100k, main100k-r2    solo. The four cells at 100,000 rows.
#   main1m, main1m-r2        solo. The four cells at 1M rows (999,000 for dbpedia768).
# Everything is written below ./$OUT. A restarted job skips the runs it finished. $OUT/analysis.txt is written by report.py.
# Exit: 0 read, 2 usage, a sum, a pin, an input or a build is wrong, 3 WEAK, 4 a run failed, 5 not confined to the lane's cpus, other: it broke.
# SQ_DRYRUN=1 runs the orchestration and the report with stand-ins and no host checks: it tests the kit, builds nothing and measures nothing.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$HERE"
export PATH="$HOME/.local/bin:$PATH"
export PYTHONDONTWRITEBYTECODE=1
set -a
# shellcheck source=config.env
. "$HERE/config.env"
set +a

OUT="${OUT:-}"
case "$OUT" in
smoke) PHASE=smoke ;;
main100k | main100k-r2) PHASE=main100k ;;
main1m | main1m-r2) PHASE=main1m ;;
*)
    echo "OUT must be smoke, main100k, main100k-r2, main1m or main1m-r2 (got '$OUT')" >&2
    exit 2
    ;;
esac
DRY="${SQ_DRYRUN:-0}"
O="${SQ_OUT_ROOT:-$HERE}/$OUT"

sha256sum --quiet -c SHA256SUMS || {
    echo "the kit differs from SHA256SUMS: a partial copy or an edit" >&2
    exit 2
}

expand() { local part a b; for part in ${1//,/ }; do a=${part%-*}; b=${part#*-}; seq "$a" "$b"; done | tr '\n' ' '; }
allowed="$(sed -n 's/^Cpus_allowed_list:[[:space:]]*//p' /proc/self/status)"
lane="${HUMEM_HOST_LANE:-}"
cpus="${HUMEM_HOST_CPUS:-}"
mkdir -p "$O"
if [ "$DRY" != 1 ]; then
    if [ -z "$cpus" ] || [ "$(expand "$allowed")" != "$(expand "$cpus")" ] || [ "$(nproc)" != 12 ] || [ "$lane" != solo ]; then
        printf 'refused: Cpus_allowed_list=%s HUMEM_HOST_CPUS=%s HUMEM_HOST_LANE=%s nproc=%s; %s needs the solo lane with 12 cpus\n' \
            "$allowed" "$cpus" "$lane" "$(nproc)" "$OUT" | tee "$O/REFUSED.txt" >&2
        exit 5
    fi
fi

{
    printf 'started %s\nhost %s\nkernel %s\nlabel %s\nphase %s\ndry %s\n' "$(date -Is)" "$(hostname)" "$(uname -srm)" "$OUT" "$PHASE" "$DRY"
    printf 'nproc %s\nCpus_allowed_list %s\nHUMEM_HOST_LANE=%s HUMEM_HOST_CPUS=%s\n' "$(nproc)" "$allowed" "$lane" "$cpus"
    printf 'tiervec_commit %s\njdk_dir %s\ngraal_sha256 %s\n' "$SQ_TIERVEC_COMMIT" "$SQ_JDK" "$SQ_GRAAL_SHA256"
    printf 'governor %s\nno_turbo %s\n' "$(cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor 2>/dev/null || echo unknown)" \
        "$(cat /sys/devices/system/cpu/intel_pstate/no_turbo 2>/dev/null || echo unknown)"
    grep -m1 'model name' /proc/cpuinfo
    printf 'uv %s\nkit sums:\n' "$(uv --version)"
    cat "$HERE/SHA256SUMS"
} >"$O/env.txt"

if [ "$DRY" = 1 ]; then
    export SQ_SIFT_PREPPED="$O/sift"
else
    [ "$(cat /sys/devices/system/cpu/intel_pstate/no_turbo)" = 1 ] || { echo "turbo is on: the rules say turbo off" >&2; exit 2; }
    [ "$(cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor)" = powersave ] || { echo "the governor is not powersave" >&2; exit 2; }
    grep -qF "\"$SQ_JDK_RUNTIME\"" "$SQ_JDK/release" || { echo "the JDK at $SQ_JDK is missing or is not $SQ_JDK_RUNTIME" >&2; exit 2; }
    (cd "$SQ_DBPEDIA_ROOT" && grep -E '  real(100k|1m)/' "$HERE/data.sha256" | sha256sum --quiet -c -) || { echo "the DBpedia data differs from data.sha256" >&2; exit 2; }
    (cd "$SQ_SIFT_ROOT" && grep -E '  sift128-l2/' "$HERE/data.sha256" | sha256sum --quiet -c -) || { echo "the SIFT data differs from data.sha256 or is not copied" >&2; exit 2; }

    # the native image builder, pinned by its sha256 (downloaded once)
    mkdir -p "$SQ_BASE/dl"
    tarball="$SQ_BASE/dl/$(basename "$SQ_GRAAL_URL")"
    [ -f "$tarball" ] || { curl -fsSL --retry 3 -o "$tarball.part" "$SQ_GRAAL_URL" && mv "$tarball.part" "$tarball"; }
    echo "$SQ_GRAAL_SHA256  $tarball" | sha256sum --quiet -c - || { echo "the GraalVM tarball differs from its pin" >&2; exit 2; }
    if [ ! -x "$SQ_BASE/graalvm/bin/native-image" ]; then
        rm -rf "$SQ_BASE/graalvm"
        mkdir -p "$SQ_BASE/graalvm"
        tar -xzf "$tarball" -C "$SQ_BASE/graalvm" --strip-components=1
    fi

    # compile the pinned sources (untimed), the way the CI of the repository does, then the native image from the same classes
    rm -rf "$O/classes"
    mkdir -p "$O/classes"
    find "$HERE/src/main/java" "$HERE/src/bench/java" -name '*.java' | LC_ALL=C sort >"$O/sources.txt"
    "$SQ_JDK/bin/javac" -d "$O/classes" --add-modules jdk.incubator.vector @"$O/sources.txt" >"$O/javac.log" 2>&1 || { cat "$O/javac.log" >&2; exit 2; }
    "$SQ_BASE/graalvm/bin/native-image" -cp "$O/classes:$HERE/src/main/resources" --no-fallback --add-modules jdk.incubator.vector \
        -H:+VectorAPISupport -o "$O/tiervec-bench" ai.humem.tiervec.Bench >"$O/image.log" 2>&1 || { tail -n 60 "$O/image.log" >&2; exit 2; }
    export SQ_VM="$SQ_JDK/bin/java" SQ_CLASSES="$O/classes" SQ_IMAGE="$O/tiervec-bench"

    # the unit-length SIFT sets (untimed; kept in SQ_BASE, their sums go into the output)
    export SQ_SIFT_PREPPED="$SQ_BASE/data"
    uv run --no-project --python 3.12 --with "numpy==$SQ_NUMPY" python -B "$HERE/prep.py" "$SQ_SIFT_ROOT/sift128-l2" "$SQ_SIFT_PREPPED" >"$O/prep.log" 2>&1 ||
        { cat "$O/prep.log" >&2; exit 2; }
    (cd "$SQ_SIFT_PREPPED" && sha256sum sift128cos-*/*) >"$O/derived.sha256"
    { "$SQ_VM" -version 2>&1; "$SQ_BASE/graalvm/bin/native-image" --version 2>&1; sha256sum "$SQ_IMAGE"; } >>"$O/env.txt"
fi

rc=0
uv run --no-project --python 3.12 python -I -B "$HERE/study.py" "$PHASE" "$O" 2>&1 | tee -a "$O/log.txt" || rc=${PIPESTATUS[0]}
printf 'finished %s rc %s\n' "$(date -Is)" "$rc" >>"$O/env.txt"
exit "$rc"
