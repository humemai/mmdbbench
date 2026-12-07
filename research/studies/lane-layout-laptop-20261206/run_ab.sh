#!/usr/bin/env bash
# run_ab.sh of lane-layout-laptop-20261206: the Worker runs `bash ./run_ab.sh` here (laptop only) with OUT=l-smoke (rehearsal: cell w1 on small data and the fsync cell, one round, writes l-smoke/PASS, never a result),
# then OUT=l-w1 (compute), l-w3 (mixed), l-w2 (bandwidth) or l-io (fsync commits): one cell over the two placements CTL (today's layout) and C4 (four compare lanes, no solo lane), every slot alone, the A/A control, all slots at once, REPS rounds.
# Screening study: does a layout of four compare lanes hold up against today's, and does the package throttle? Not a benchmark result.
# One row per run goes to OUT/rows.jsonl (resumable: a finished run is not repeated); OUT/analysis.txt is analyze_place.py's text.
# Exit 0 done, 2 refused, 3 three failed runs in a row or memory short, 4 the cpus cannot be used as named.
# Env: HOST=laptop (default: hostname), REPS, GATE_C_OVERRIDE, STUDY_DRY=1 (no lane check: a rehearsal), HUMEM_HOST_CPUS (the Worker sets it).
set -euo pipefail
H="$(cd "$(dirname "$0")" && pwd)"
cd "$H"
OUT="${OUT:?OUT must be l-smoke, l-w1, l-w2, l-w3 or l-io}"
case "$OUT" in
l-smoke | l-w1 | l-w2 | l-w3 | l-io) ;;
*) echo "run_ab.sh: OUT must be l-smoke, l-w1, l-w2, l-w3 or l-io (got '$OUT')" >&2; exit 2 ;;
esac
(sha256sum --quiet -c SHA256SUMS) || { echo "run_ab.sh: the kit differs from SHA256SUMS" >&2; exit 2; }
set -a
# shellcheck source=config.env
. "$H/config.env"
set +a
if [ "${STUDY_DRY:-0}" != 1 ]; then
    if [ "$HOST" != "$(hostname -s)" ]; then echo "run_ab.sh: HOST=$HOST but this machine is $(hostname -s); STUDY_DRY=1 for a rehearsal" >&2; exit 2; fi
    case "${HUMEM_HOST_LANE:-}" in
    solo) ;;
    *) echo "run_ab.sh: needs the Worker's solo lane (HUMEM_HOST_LANE=${HUMEM_HOST_LANE:-}); STUDY_DRY=1 for a rehearsal" >&2; exit 2 ;;
    esac
fi
if [ "$OUT" != l-smoke ] && ! [ -f l-smoke/PASS ]; then echo "run_ab.sh: run OUT=l-smoke first (it writes l-smoke/PASS)" >&2; exit 2; fi
if [ "$HOST" != laptop ]; then echo "run_ab.sh: this study is for the laptop only (HOST=$HOST)" >&2; exit 2; fi
if [ "$OUT" = l-io ] || [ "$OUT" = l-smoke ]; then
    mkdir -p "$W4_DIR"
    fstype="$(df --output=fstype "$W4_DIR" | tail -n 1 | tr -d ' ')"
    case "$fstype" in tmpfs | ramfs | overlay | squashfs) echo "run_ab.sh: W4_DIR $W4_DIR is on $fstype, not a real disk" >&2; exit 2 ;; esac
fi
if [ -n "${GATE_C_OVERRIDE:-}" ]; then GATE_C="$GATE_C_OVERRIDE"; export GATE_C; fi
mkdir -p "$OUT"
touch "$OUT/rows.jsonl"
export OUT
{
    printf 'started %s\nhost %s (HOST=%s)\nkernel %s\nout %s\nkit %s\nlane %s cpus %s\n' "$(date -Is)" "$(hostname)" "$HOST" "$(uname -srm)" "$OUT" "$(sha256sum SHA256SUMS | cut -d' ' -f1)" "${HUMEM_HOST_LANE:-}" "${HUMEM_HOST_CPUS:-}"
    printf 'Cpus_allowed_list %s\n' "$(sed -n 's/^Cpus_allowed_list:[[:space:]]*//p' /proc/self/status)"
    printf 'nice %s\n' "$(nice)"
    grep -m1 'model name' /proc/cpuinfo
    lscpu | grep -E 'Thread\(s\) per core|L2 cache|L3 cache' || true
    grep -E 'MemTotal|MemAvailable' /proc/meminfo
    printf 'governor %s no_turbo %s\n' "$(cat /sys/devices/system/cpu/cpu4/cpufreq/scaling_governor 2> /dev/null || echo unknown)" "$(cat /sys/devices/system/cpu/intel_pstate/no_turbo 2> /dev/null || echo unknown)"
    printf 'uv %s python %s numpy %s\n' "$(uv --version)" "$PYV" "$NUMPY"
    printf 'gate_c %s cool_min_s %s cool_cap_s %s reps %s\n' "$GATE_C" "$COOL_MIN_S" "$COOL_CAP_S" "$REPS"
    printf 'cpus topology (cpu: siblings, L2 shared with):\n'
    for c in /sys/devices/system/cpu/cpu[0-9]*; do printf '  %s sib %s l2 %s\n' "${c##*/}" "$(cat "$c/topology/thread_siblings_list" 2> /dev/null)" "$(cat "$c/cache/index2/shared_cpu_list" 2> /dev/null)"; done
    df -h "$W4_DIR" 2> /dev/null | tail -1 || true
} >> "$OUT/env.txt"
rc=0
# no taskset here: the driver widens its own affinity to the cpus the placements name (the claim has the host to itself) and runs on DRIVER_CPU
uv run --no-project --quiet --python "$PYV" python "$H/place_driver.py" 2>&1 | tee -a "$OUT/run.log" || rc=$?
if [ "$rc" != 0 ]; then echo "run_ab.sh: place_driver.py exited $rc" >&2; exit "$rc"; fi
uv run --no-project --quiet --python "$PYV" python "$H/analyze_place.py" "$OUT/rows.jsonl" > "$OUT/analysis.txt"
cat "$OUT/analysis.txt"
if [ "$OUT" = l-smoke ]; then
    if grep -q '"ok": true' "$OUT/rows.jsonl" && ! grep -q '"ok": false' "$OUT/rows.jsonl"; then date -Is > "$OUT/PASS"; else echo "run_ab.sh: smoke had a failed run or no run, no $OUT/PASS" >&2; exit 3; fi
fi
exit 0
