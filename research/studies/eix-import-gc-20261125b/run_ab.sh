#!/usr/bin/env bash
# Native IMPORT DATABASE and the initial heap (ArcadeData/arcadedb-python #369). README.md has the question, arms, figures and rules.
# The mini's Worker runs `bash ./run_ab.sh` here on a compare lane with OUT=<label>; output in night.log. Labels:
#   eig-smoke   the rehearsal: setup, every arm, the answer checks, the collector profile and the scorer at 2,000 and 10,000, two rounds. Never a result.
#   eig-main    the timed study
#   eig-r2      the one declared rerun, after a GRAY, INVALID or WEAK eig-main
# A stopped run resumes when queued again: finished units are kept, a unit with a missing cell is run again.
# Exit: 0 scored, 2 usage, a changed kit or too little disk or memory, 3 INVALID or WEAK (not decided), 4 identity or setup failed or three
# failed cells in a row, 5 not confined to one compare lane, 6 a failed cell or a wrong answer (a finding), 75 paused at NIGHT_DEADLINE,
# 124 time limit.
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
eig-smoke | eig-main | eig-r2) ;;
*)
    echo "OUT must be eig-smoke, eig-main or eig-r2 (got '$OUT')" >&2
    exit 2
    ;;
esac
O="$HERE/$OUT"

(cd "$HERE" && sha256sum --quiet -c SHA256SUMS) || {
    echo "the files differ from SHA256SUMS: a partial copy or an edit" >&2
    exit 2
}
allowed="$(sed -n 's/^Cpus_allowed_list:[[:space:]]*//p' /proc/self/status)"
lane="${HUMEM_HOST_LANE:-}"
cpus="${HUMEM_HOST_CPUS:-}"
if [ -z "$cpus" ] || [ "$allowed" != "$cpus" ] || [ "$(nproc)" != 2 ] || [[ "$lane" != compare[123] ]]; then
    mkdir -p "$O"
    printf 'refused: Cpus_allowed_list=%s HUMEM_HOST_CPUS=%s HUMEM_HOST_LANE=%s nproc=%s; this study needs the two cores of one compare lane\n' \
        "$allowed" "$cpus" "$lane" "$(nproc)" | tee "$O/REFUSED.txt" >&2
    exit 5
fi
if [ "$OUT" = eig-r2 ]; then
    [ -f "$HERE/eig-main/verdict.json" ] && grep -Eq '"verdict": "(GRAY|INVALID|WEAK)"' "$HERE/eig-main/verdict.json" || {
        echo "eig-r2 is only for a finished eig-main whose verdict is GRAY, INVALID or WEAK" >&2
        exit 2
    }
fi
mkdir -p "$O"
kit="$(sha256sum SHA256SUMS | cut -d' ' -f1)"
if [ -f "$O/kit.sha256" ] && [ "$(cat "$O/kit.sha256")" != "$kit" ]; then
    echo "$O holds results of another version of this kit: they are not mixed; use another folder" >&2
    exit 2
fi
printf '%s\n' "$kit" >"$O/kit.sha256"
rm -f "$O/analysis.txt"

if [ "$OUT" = eig-smoke ]; then
    export KIT_N_SMALL=2000 KIT_N_BIG=10000 KIT_CHUNK=1000 KIT_ROUNDS=2 KIT_MAXR=2 KIT_GATE_CAP_S=20 KIT_MIN_FREE_GB=5 KIT_MIN_AVAIL_GB=6
fi
free_gb="$(df -BG --output=avail "$HERE" | tail -n 1 | tr -dc '0-9')"
avail_gb="$(awk '/^MemAvailable:/{printf "%d", $2 / 1048576}' /proc/meminfo)"
if [ "$free_gb" -lt "$KIT_MIN_FREE_GB" ] || [ "$avail_gb" -lt "$KIT_MIN_AVAIL_GB" ]; then
    echo "too little room: ${free_gb} GB free disk (need $KIT_MIN_FREE_GB), ${avail_gb} GB available memory (need $KIT_MIN_AVAIL_GB)" >&2
    exit 2
fi

{
    printf 'started %s\nhost %s\nkernel %s\nlabel %s\nkit %s\n' "$(date -Is)" "$(hostname)" "$(uname -srm)" "$OUT" "$kit"
    printf 'uv %s\nnproc %s\nfree_disk_gb %s\navail_mem_gb %s\n' "$(uv --version)" "$(nproc)" "$free_gb" "$avail_gb"
    grep -E '^Cpus_allowed_list' /proc/self/status
    printf 'HUMEM_HOST_LANE=%s HUMEM_HOST_CPUS=%s HUMEM_HOST_LANE_CLASS=%s HUMEM_HOST_CELL_CLASS=%s\n' "${HUMEM_HOST_LANE:-}" "${HUMEM_HOST_CPUS:-}" "${HUMEM_HOST_LANE_CLASS:-}" "${HUMEM_HOST_CELL_CLASS:-}"
    printf 'no_turbo %s\ngovernor %s\n' "$(cat /sys/devices/system/cpu/intel_pstate/no_turbo 2>/dev/null || echo unread)" "$(cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor 2>/dev/null || echo unread)"
    df -T "$HERE" | tail -n 1
    grep -E 'MemTotal|MemAvailable' /proc/meminfo
    env | grep -E '^KIT_' | sort | sed 's/^/effective /'
} >>"$O/env.txt"

# fetch first, with the wheel hash checked; nothing after this needs the network
file="$(PYTHONDONTWRITEBYTECODE=1 uv run --no-project --python "$KIT_PYTHON" python "$HERE/study.py" fetch arcadedb "$KIT_WHEEL_VERSION" "$KIT_NATIVE_WHEEL_SHA256" "$HERE/wheels")" || {
    echo "the native wheel could not be fetched with its pinned hash" >&2
    exit 4
}
UVRUN=(uv run --no-project --python "$KIT_PYTHON" --with "$file" --with "numpy==$KIT_NUMPY")
(cd / && "${UVRUN[@]}" python -c 'import arcadedb, numpy')
export UV_OFFLINE=1
export PYTHONDONTWRITEBYTECODE=1
"${UVRUN[@]}" python "$HERE/study.py" check "$HERE/files-native.sha256" >>"$O/env.txt" || {
    echo "the installed wheel is not the pinned one (see $O/env.txt)" >&2
    exit 4
}
rc=0
timeout "$KIT_MAX_SECONDS" "${UVRUN[@]}" python "$HERE/study.py" "$O" 2>&1 | tee -a "$O/log.txt" || rc=$?
printf 'finished %s rc %s\n' "$(date -Is)" "$rc" >>"$O/env.txt"
rm -rf -- "$O/db"
if [ "$rc" != 75 ] && [ "$rc" != 124 ]; then rm -rf -- "$O/data"; fi
if [ "$OUT" = eig-smoke ] && [ "$rc" = 3 ]; then
    # two rounds cannot be timed: WEAK is expected, but every answer must be right and the collector log of both arms must be there
    if "${UVRUN[@]}" python -c 'import json, sys; v = json.load(open(sys.argv[1])); p = json.load(open(sys.argv[2])); g = {(x["n"], x["arm"]): x["gc_lines"] for x in p}; big = max(x["n"] for x in p); sys.exit(0 if not v["failed_cells"] and len(p) == 4 and all(x["ok"] for x in p) and g[(big, "A")] > g[(big, "B")] else 1)' "$O/verdict.json" "$O/profile.json"; then rc=0; else rc=6; fi
fi
if [ -f "$O/analysis.txt" ]; then tail -n 40 "$O/analysis.txt"; fi
echo "exit $rc: report in $O/analysis.txt"
exit "$rc"
