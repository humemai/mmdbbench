#!/usr/bin/env bash
# vector crash and concurrency study (mmdbbench#107; PREREG.md has the questions and rules). The mini's Worker starts this in the study folder as
# `bash ./run_ab.sh` with OUT=<label> in the environment; output goes to night.log. Labels:
#   smoke        untimed (claim cpu 6, no cpus). Download, compile, seed, short A and B on both JDKs. Never a result.
#   a, a-r2      untimed (claim cpu 6, no cpus). Study A (kill -9).
#   b, b-r2      timed (claim cpu 12, cpus 0-11, the P cores of the mini). Study B (concurrent writers and readers; many small indexes).
# Everything is written below ./$OUT; databases go below $VC_BASE/work/$OUT. A label is run once: an existing result folder is refused (results are
# appended, a second start would mix two runs). $OUT/analysis.txt is written by score.py.
# Exit: 0 judged (PASS or FAIL; smoke: every process ran), 2 usage, a sum, a pin, an input or a build is wrong, 3 INCOMPLETE, 4 a process failed,
# 5 b or b-r2 not confined to its claim's cpus (HUMEM_HOST_CPUS), or the cpus are not 12.
# VC_DRYRUN=1 runs the orchestration and the judge with stand-ins and no host checks: it tests the kit, loads no engine and measures nothing.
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
a | a-r2) PHASE=a ;;
b | b-r2) PHASE=b ;;
*)
    echo "OUT must be smoke, a, a-r2, b or b-r2 (got '$OUT')" >&2
    exit 2
    ;;
esac
DRY="${VC_DRYRUN:-0}"
O="${VC_OUT_ROOT:-$HERE}/$OUT"
[ "$DRY" != 1 ] || VC_BASE="${VC_OUT_ROOT:?a dry run needs VC_OUT_ROOT}/base"

sha256sum --quiet -c SHA256SUMS || {
    echo "the kit differs from SHA256SUMS: a partial copy or an edit" >&2
    exit 2
}
for v in VC_WHEEL_URL VC_WHEEL_SHA256 VC_ENGINE_JAR_SHA256 VC_ENGINE_BUILD; do
    [ "${!v}" != OPEN ] || { echo "$v is OPEN: fill the pins with fill.py after the release" >&2; exit 2; }
done

expand() { local part a b; for part in ${1//,/ }; do a=${part%-*}; b=${part#*-}; seq "$a" "$b"; done | tr '\n' ' '; }
allowed="$(sed -n 's/^Cpus_allowed_list:[[:space:]]*//p' /proc/self/status)"
cpus="${HUMEM_HOST_CPUS:-}"
if [ "$DRY" != 1 ] && [ "$PHASE" = b ]; then
    if [ -z "$cpus" ] || [ "$(expand "$allowed")" != "$(expand "$cpus")" ] || [ "$(nproc)" != 12 ]; then
        printf 'refused: Cpus_allowed_list=%s HUMEM_HOST_CPUS=%s nproc=%s; %s needs a claim with its own 12 cpus\n' \
            "$allowed" "$cpus" "$(nproc)" "$OUT" >&2
        exit 5
    fi
fi
[ ! -e "$O/env.txt" ] || { echo "$O holds a run already: use the -r2 label, declared" >&2; exit 2; }
mkdir -p "$O" "$VC_BASE"
WORK="$VC_BASE/work/$OUT"
rm -rf "${WORK:?}"
mkdir -p "$WORK"

{
    printf 'started %s\nhost %s\nkernel %s\nlabel %s\nphase %s\ndry %s\n' "$(date -Is)" "$(hostname)" "$(uname -srm)" "$OUT" "$PHASE" "$DRY"
    printf 'nproc %s\nCpus_allowed_list %s\nHUMEM_HOST_CPU=%s HUMEM_HOST_CPUS=%s HUMEM_HOST_MEMORY_GB=%s\n' "$(nproc)" "$allowed" "${HUMEM_HOST_CPU:-}" "$cpus" "${HUMEM_HOST_MEMORY_GB:-}"
    printf 'engine %s wheel_sha256 %s engine_jar_sha256 %s build %s\n' "$VC_ENGINE_VERSION" "$VC_WHEEL_SHA256" "$VC_ENGINE_JAR_SHA256" "$VC_ENGINE_BUILD"
    printf 'governor %s\nno_turbo %s\n' "$(cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor 2>/dev/null || echo unknown)" \
        "$(cat /sys/devices/system/cpu/intel_pstate/no_turbo 2>/dev/null || echo unknown)"
    grep -m1 'model name' /proc/cpuinfo
    printf 'kit sums:\n'
    cat "$HERE/SHA256SUMS"
} >"$O/env.txt"

# shellcheck source=stages.sh
. "$HERE/stages.sh"
rc=0
run_phase || rc=$?
printf 'finished %s rc %s\n' "$(date -Is)" "$rc" >>"$O/env.txt"
exit "$rc"
