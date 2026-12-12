#!/usr/bin/env bash
# Agent-memory vector workload at the larger unit on the release pair (humemai/mmdbbench#105); PREREG.md has the question, the arms, and the rules.
# The mini's Worker starts this in the study folder as `bash ./run_ab.sh` with OUT=<label> in the environment. Labels (one per package):
#   smoke-native, smoke-jvm   timed claim (cpu 12, cpus 0-11). Fetch the wheel, build the databases, one run of every arm at the real size, projected hours. Never a result.
#   native, jvm               timed claim (cpu 12, cpus 0-11). The study of one package. Needs the passed smoke of that package.
#   native-r2, jvm-r2         timed claim (cpu 12, cpus 0-11). The one rerun of a package that was INVALID or WEAK.
# Everything is written below ./$OUT, $OUT/analysis.txt last. A restarted job skips the runs it finished.
# Exit: 0 read (smoke: SMOKE OK), 2 usage, sums, a pin or an input is wrong, or INVALID, 3 WEAK, 4 the smoke failed, 5 not confined to the claim's
# cpus (HUMEM_HOST_CPUS), 124 time limit, other: it broke.
# AM_DRYRUN=1 (with AM_OUT_ROOT) runs the same files with the stand-in package of standin/ and made-up data: it tests the kit and measures nothing.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$HERE"
export PATH="$HOME/.local/bin:$PATH" PYTHONDONTWRITEBYTECODE=1
set -a
# shellcheck source=config.env
. "$HERE/config.env"
set +a
OUT="${OUT:-}"
case "$OUT" in
smoke-native) PHASE=smoke PKG=native LIMIT=14400 ;;
smoke-jvm) PHASE=smoke PKG=jvm LIMIT=14400 ;;
native | native-r2) PHASE=main PKG=native LIMIT=108000 ;;
jvm | jvm-r2) PHASE=main PKG=jvm LIMIT=108000 ;;
*)
    echo "OUT must be smoke-native, smoke-jvm, native, jvm, native-r2 or jvm-r2 (got '$OUT')" >&2
    exit 2
    ;;
esac
DRY="${AM_DRYRUN:-0}"
O="$HERE/$OUT"
[ "$DRY" = 1 ] && O="${AM_OUT_ROOT:?a dry run needs AM_OUT_ROOT}/$OUT"
sha256sum --quiet -c SHA256SUMS || {
    echo "the kit differs from SHA256SUMS: a partial copy or an edit" >&2
    exit 2
}
if [ -e "$O/FINAL" ]; then
    echo "$O is finished: a rerun takes the next label" >&2
    exit 2
fi
expand() { local part a b; for part in ${1//,/ }; do a=${part%-*}; b=${part#*-}; seq "$a" "$b"; done | tr '\n' ' '; }
allowed="$(sed -n 's/^Cpus_allowed_list:[[:space:]]*//p' /proc/self/status)"
cpus="${HUMEM_HOST_CPUS:-}"
mkdir -p "$O"
kit_id="$(sha256sum <SHA256SUMS | cut -d' ' -f1)"
if [ "$DRY" = 1 ]; then
    export AM_VERSION=0.0.0 AM_ENGINE_BUILD=standin AM_BASE="$AM_OUT_ROOT/base" AM_UNIT=n500 AM_T=300 AM_EXT=100 AM_INSBASE=500
    export AM_DATA768="$AM_OUT_ROOT/base/d768" AM_DATA1536M="$AM_OUT_ROOT/base/d1536" AM_WHEELFILE=standin
else
    if grep -q '=PENDING' config.env; then
        echo "pins are still PENDING: run fill.py first" >&2
        exit 2
    fi
    if [ -z "$cpus" ] || [ "$(expand "$allowed")" != "$(expand "$cpus")" ] || [ "$(nproc)" != "$AM_NPROC" ]; then
        printf 'refused: Cpus_allowed_list=%s HUMEM_HOST_CPUS=%s nproc=%s; %s needs a claim with its own %s cpus\n' \
            "$allowed" "$cpus" "$(nproc)" "$OUT" "$AM_NPROC" | tee "$O/REFUSED.txt" >&2
        exit 5
    fi
    [ "$(cat /sys/devices/system/cpu/intel_pstate/no_turbo)" = 1 ] || { echo "turbo is on: the registration says turbo off" >&2; exit 2; }
    [ "$(cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor)" = powersave ] || { echo "the governor is not powersave" >&2; exit 2; }
    (cd "$AM_BASE/data" && sha256sum --quiet -c "$HERE/data.sha256") || { echo "the study data differs from data.sha256" >&2; exit 2; }
    (cd "$AM_DATA768" && sha256sum --quiet -c "$HERE/base768.sha256") || { echo "base.npy differs from base768.sha256" >&2; exit 2; }
fi
export AM_PKG="$PKG" AM_WHEEL="$AM_VERSION" AM_PREP="$AM_BASE/prep-$PKG"
if [ "$DRY" != 1 ]; then
    if [ "$PKG" = jvm ]; then url="$AM_JVM_WHEEL_URL" want="$AM_JVM_WHEEL_SHA256"; else url="$AM_NATIVE_WHEEL_URL" want="$AM_NATIVE_WHEEL_SHA256"; fi
    export AM_WHEELFILE="$AM_BASE/wheels/${url##*/}"
    if [ "$PHASE" = smoke ]; then
        mkdir -p "$AM_BASE/wheels"
        [ -f "$AM_WHEELFILE" ] || { curl -fsSL --retry 3 -o "$AM_WHEELFILE.part" "$url" && mv "$AM_WHEELFILE.part" "$AM_WHEELFILE"; }
    fi
    [ "$(sha256sum <"$AM_WHEELFILE" | cut -d' ' -f1)" = "$want" ] || { echo "the wheel differs from its pin: $AM_WHEELFILE" >&2; exit 2; }
fi
marker="$AM_BASE/markers/smoke-$PKG.OK"
if [ "$PHASE" = main ] && [ "$(cat "$marker" 2>/dev/null)" != "$kit_id" ]; then
    echo "no passed smoke-$PKG of this kit" >&2
    exit 2
fi
if [ "$PHASE" = smoke ]; then
    rm -f "$marker"
    mkdir -p "$AM_BASE/markers" "$AM_PREP"
    # the data files are shared by both packages; the databases are built per package
    if [ "$DRY" != 1 ]; then
        cp "$AM_BASE"/data/{ins768.npy,qset.npy,plan.npy,ins_sims.npy,pre_top_100000.npz,data.json} "$AM_PREP/"
        uv run --no-project --python 3.12 --with "$AM_WHEELFILE" --with "numpy==$AM_NUMPY" python -I -c pass # fills the cache; the runs are offline
    fi
fi
{
    printf 'started %s\nhost %s\nkernel %s\nlabel %s\nphase %s\npackage %s\ndry %s\n' "$(date -Is)" "$(hostname)" "$(uname -srm)" "$OUT" "$PHASE" "$PKG" "$DRY"
    printf 'nproc %s\nCpus_allowed_list %s\nHUMEM_HOST_CPU=%s HUMEM_HOST_CPUS=%s HUMEM_HOST_MEMORY_GB=%s\n' "$(nproc)" "$allowed" "${HUMEM_HOST_CPU:-}" "$cpus" "${HUMEM_HOST_MEMORY_GB:-}"
    printf 'version %s engine_build %s wheel %s arms %s\n' "$AM_VERSION" "$AM_ENGINE_BUILD" "$AM_WHEELFILE" "$AM_ARMS"
    printf 'governor %s\nno_turbo %s\nuv %s\nkit sums:\n' "$(cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor 2>/dev/null || echo unknown)" \
        "$(cat /sys/devices/system/cpu/intel_pstate/no_turbo 2>/dev/null || echo unknown)" "$(uv --version)"
    cat "$HERE/SHA256SUMS"
} >"$O/env.txt"
rc=0
timeout "$LIMIT" uv run --no-project --python 3.12 python -I -B "$HERE/study.py" "$PHASE" "$PKG" "$O" 2>&1 | tee -a "$O/log.txt" || rc=${PIPESTATUS[0]}
if [ "$PHASE" = smoke ] && [ "$rc" = 0 ]; then printf '%s\n' "$kit_id" >"$marker"; fi
if [ "$PHASE" = smoke ] && [ "$rc" != 0 ] && [ "$rc" != 124 ]; then rc=4; fi
case "$rc" in 0 | 2 | 3 | 4) [ -e "$O/analysis.txt" ] && : >"$O/FINAL" ;; esac
printf 'finished %s rc %s\n' "$(date -Is)" "$rc" >>"$O/env.txt"
exit "$rc"
