#!/usr/bin/env bash
# idxread-357: the read side of the index recommendation (ArcadeData/arcadedb-python #357).
# The Worker runs `bash ./run_ab.sh` here on a laptop compare lane (two cores) with OUT=<label>. Labels:
#   smoke   a rehearsal on the newest released wheels at tiny sizes, one round. Never a result. Writes smoke/PASS.
#   main    the study on the 26.12.1.dev2 wheels of both packages (needs a passed smoke of this kit)
# Exit: 0 read, 2 usage or a changed kit or too little room, 4 identity, wheels or environment, 5 not confined to two cores, 6 a failed cell
# or a figure that is INVALID, 7 deadline. IDX_DRYRUN=1 skips the lane checks (needs IDX_OUT_ROOT).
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
smoke | smoke2) LABEL=smoke ;;
main | main-r2) LABEL=main ;;
*) echo "OUT must be smoke, smoke2, main or main-r2 (got '$OUT')" >&2; exit 2 ;;
esac
DRY="${IDX_DRYRUN:-0}"
ROOT="$HERE"
if [ "$DRY" = 1 ]; then ROOT="${IDX_OUT_ROOT:?a dry run needs IDX_OUT_ROOT}"; fi
O="$ROOT/$OUT"
mkdir -p "$O"
[ "${IDX_MAIN_VERSION}" != PENDING ] || [ "$LABEL" = smoke ] || { echo "run_ab.sh: IDX_MAIN_VERSION is PENDING: the final release is not pinned" >&2; exit 2; }
KIT="$(cat config.env run_ab.sh study.py cell.py | sha256sum | cut -d' ' -f1)"
export IDX_KIT="$KIT"
if [ -f "$O/kit.sha256" ] && [ "$(cat "$O/kit.sha256")" != "$KIT" ]; then
    echo "$O holds results of another version of this kit: they are not mixed" >&2
    exit 2
fi
printf '%s\n' "$KIT" >"$O/kit.sha256"
allowed="$(sed -n 's/^Cpus_allowed_list:[[:space:]]*//p' /proc/self/status)"
if [ "$DRY" != 1 ]; then
    lane="${HUMEM_HOST_LANE:-}"
    if [ "$(nproc)" != 2 ] || [ -z "${HUMEM_HOST_CPUS:-}" ] || [ "$allowed" != "$HUMEM_HOST_CPUS" ] || [[ "$lane" != compare1 && "$lane" != compare2 && "$lane" != compare3 && "$lane" != compare4 ]]; then
        printf 'refused: Cpus_allowed_list=%s HUMEM_HOST_CPUS=%s HUMEM_HOST_LANE=%s nproc=%s; this study needs the two cores of a laptop compare lane\n' \
            "$allowed" "${HUMEM_HOST_CPUS:-}" "$lane" "$(nproc)" | tee "$O/REFUSED.txt" >&2
        exit 5
    fi
fi
if [ "$LABEL" = main ] && ! grep -qxF -- "$KIT" "$ROOT"/smoke*/PASS 2>/dev/null; then
    echo "no passed smoke of this kit below $ROOT: queue OUT=smoke first" >&2
    exit 4
fi
free_gb="$(df -BG --output=avail "$HERE" | tail -n 1 | tr -dc '0-9')"
avail_gb="$(awk '/^MemAvailable:/{printf "%d", $2 / 1048576}' /proc/meminfo)"
if [ "$free_gb" -lt "$IDX_MIN_FREE_GB" ] || [ "$avail_gb" -lt "$IDX_MIN_AVAIL_GB" ]; then
    echo "too little room: ${free_gb} GB free disk, ${avail_gb} GB available memory" >&2
    exit 2
fi
if [ "$LABEL" = smoke ]; then
    export IDX_VERSION="$IDX_SMOKE_VERSION" IDX_ROWS="$IDX_SMOKE_ROWS" IDX_ROUNDS="$IDX_SMOKE_ROUNDS" IDX_SCAN_CALLS=5
else
    export IDX_VERSION="$IDX_MAIN_VERSION" IDX_SCAN_CALLS=20
fi
{
    printf 'started %s\nhost %s\nkernel %s\nlabel %s\nkit %s\nwheels %s\n' "$(date -Is)" "$(hostname)" "$(uname -srm)" "$OUT" "$KIT" "$IDX_VERSION"
    printf 'uv %s\nnproc %s\nCpus_allowed_list %s\n' "$(uv --version)" "$(nproc)" "$allowed"
    printf 'HUMEM_HOST_LANE=%s HUMEM_HOST_CPUS=%s HUMEM_HOST_MEMORY_GB=%s\n' "${HUMEM_HOST_LANE:-}" "${HUMEM_HOST_CPUS:-}" "${HUMEM_HOST_MEMORY_GB:-}"
    printf 'no_turbo %s\ngovernor %s\n' "$(cat /sys/devices/system/cpu/intel_pstate/no_turbo 2>/dev/null || echo unread)" "$(cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor 2>/dev/null || echo unread)"
    grep -E 'MemTotal|MemAvailable' /proc/meminfo
    env | grep -E '^IDX_' | sort | sed 's/^/effective /'
} >>"$O/env.txt"
# both packages must resolve at this version before any cell runs (the 26.12.1 wheels exist only after the release)
for pkg in arcadedb arcadedb-jvm; do
    if ! (cd / && uv run --no-project --python "$IDX_PYTHON" --with "$pkg==$IDX_VERSION" python -I -c 'import arcadedb; print(arcadedb.__backend__, arcadedb.__version__)') >>"$O/env.txt" 2>&1; then
        echo "$pkg==$IDX_VERSION cannot be installed (see $O/env.txt)" >&2
        exit 4
    fi
done
export IDX_DEADLINE=$(($(date +%s) + IDX_MAX_SECONDS))
rm -f "$O/cells.jsonl" "$O/analysis.txt" "$O/verdict.json" "$O/PASS"
rc=0
set +e
uv run --no-project --python "$IDX_PYTHON" python -I -B "$HERE/study.py" run "$O" 2>&1 | tee -a "$O/log.txt"
rc="${PIPESTATUS[0]}"
set -e
srcrc=0
uv run --no-project --python "$IDX_PYTHON" python -I -B "$HERE/study.py" score "$O" >>"$O/log.txt" 2>&1 || srcrc=$?
if [ "$rc" = 0 ]; then rc="$srcrc"; fi
if [ "$LABEL" = smoke ] && [ "$rc" = 0 ]; then printf '%s\n' "$KIT" >"$O/PASS"; fi
printf 'finished %s rc %s\n' "$(date -Is)" "$rc" >>"$O/env.txt"
rm -rf -- "$O/work"
if [ -f "$O/analysis.txt" ]; then cat "$O/analysis.txt"; fi
echo "exit $rc: report in $O/analysis.txt"
exit "$rc"
