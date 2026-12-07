#!/usr/bin/env bash
# run_ab.sh: the Worker runs `bash ./run_ab.sh` here with OUT=smoke (tiny scale, k up to 3, W1 and W2, never a result), OUT=ladder (the full ladder: every
# workload, every k, the host's sweeps: laptop phys and pack, mini phys and ht) or OUT=ladder-e (mini only: the E-core sweep as its own row set).
# Screening study: how many copies of a timed job fit side by side before each copy slows by 5, 10 and 20 percent. Not a benchmark result.
# One row per run (k copies at once) goes to OUT/rows.jsonl (resumable: a finished run is not repeated); OUT/analysis.txt is analyze.py's text.
# Exit 0 done, 2 refused, 3 three failed runs in a row or memory short, 4 the cpu layout differs from config.env.
# Env: HOST=laptop|mini (default: hostname), WORKLOADS="w1 w2 ..." (subset, to split a claim), REPS, GATE_C (override), STUDY_DRY=1 (no lane check: a rehearsal),
#      HUMEM_HOST_CPUS (the Worker sets it; the driver runs inside it).
set -euo pipefail
H="$(cd "$(dirname "$0")" && pwd)"
cd "$H"
OUT="${OUT:?OUT must be smoke, ladder or ladder-e}"
case "$OUT" in
smoke | ladder | ladder-e) ;;
*) echo "run_ab.sh: OUT must be smoke, ladder or ladder-e (got '$OUT')" >&2; exit 2 ;;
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
    bulk) [ "$OUT" = ladder-e ] || { echo "run_ab.sh: lane bulk carries only OUT=ladder-e" >&2; exit 2; } ;;
    *) echo "run_ab.sh: needs the Worker's solo lane (HUMEM_HOST_LANE=${HUMEM_HOST_LANE:-}); STUDY_DRY=1 for a rehearsal" >&2; exit 2 ;;
    esac
fi
if [ "$OUT" != smoke ] && ! [ -f smoke/PASS ]; then echo "run_ab.sh: run OUT=smoke first (it writes smoke/PASS)" >&2; exit 2; fi
if [ "$OUT" = ladder-e ] && [ "$HOST" != mini ]; then echo "run_ab.sh: ladder-e exists only on the mini" >&2; exit 2; fi
if [ "$OUT" != smoke ] && [[ " ${WORKLOADS:-w1 w2 w3 w4} " == *" w4 "* ]]; then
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
    printf 'gate_c %s cool_min_s %s cool_cap_s %s reps %s workloads %s\n' "$GATE_C" "$COOL_MIN_S" "$COOL_CAP_S" "$REPS" "${WORKLOADS:-default}"
    df -h "$W4_DIR" 2> /dev/null | tail -1 || true
} >> "$OUT/env.txt"
PIN=()
if [ -n "${HUMEM_HOST_CPUS:-}" ]; then PIN=(taskset -c "$HUMEM_HOST_CPUS"); fi
rc=0
"${PIN[@]}" uv run --no-project --quiet --python "$PYV" python "$H/driver.py" 2>&1 | tee -a "$OUT/run.log" || rc=$?
if [ "$rc" != 0 ]; then echo "run_ab.sh: driver.py exited $rc" >&2; exit "$rc"; fi
uv run --no-project --quiet --python "$PYV" python "$H/analyze.py" "$OUT/rows.jsonl" > "$OUT/analysis.txt"
cat "$OUT/analysis.txt"
if [ "$OUT" = smoke ]; then
    if grep -q '"ok": true' smoke/rows.jsonl && ! grep -q '"ok": false' smoke/rows.jsonl; then date -Is > smoke/PASS; else echo "run_ab.sh: smoke had a failed run or no run, no smoke/PASS" >&2; exit 3; fi
fi
exit 0
