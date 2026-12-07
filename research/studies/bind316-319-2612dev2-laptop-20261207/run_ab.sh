#!/usr/bin/env bash
# bind316-319: two small timed measurements of the Python bindings on a laptop compare lane (ArcadeData/arcadedb-python #316 and #319), on the 26.12.1.dev2 wheels.
# The questions, arms, figures and rules are in PREREG-316.md and PREREG-319.md, the pins and sizes in config.env (written by fill.py).
# The laptop's Worker runs `bash ./run_ab.sh` here on a laptop compare lane (compare1 to compare4; each lane has its own two cores and its own per-core-pair timed lock) with OUT=<label>; output in night.log. Labels, in queue order:
#   smoke       every unit and arm at tiny sizes, two rounds. Never a result. Writes smoke/PASS-<unit>.
#   d316-main   #316 (d316-r2: the one declared rerun, after a d316-main that did not read every figure)
#   v319-main   #319 (v319-r2: the same for #319)
# The desktop (code, chrome, claude) is held on cores 0-3 by the Worker for the length of the job (desktop_cpus in the Worker's worker.toml, humem-ops#633); this script only checks that it is, and refuses with exit 4 when it is not.
# A run can start at any hour. Its time limit is KIT_MAX_SECONDS (config.env); no round starts that is not expected to end 15 minutes before it.
# Exit: 0 read, 2 usage, a changed kit, an open pin or a failed preflight, 3 a figure is INVALID or WEAK, 4 identity, wheel, confinement or rehearsal failure,
# 5 not on the two cores of a laptop compare lane, 6 a failed cell or a wrong answer, 124 time limit. END_CODES declares 3 as the end of a finished run.
# KIT_DRYRUN=1 (needs KIT_OUT_ROOT) runs the orchestration, the cells and the report with a stand-in package in standin/ and no host checks: it tests the kit and measures nothing.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$HERE"
export PATH="$HOME/.local/bin:$PATH"
export PYTHONDONTWRITEBYTECODE=1
export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"
set -a
# shellcheck source=config.env
. "$HERE/config.env"
set +a

OUT="${OUT:-}"
case "$OUT" in
smoke | smoke2 | smoke3) STUDY=smoke ;; # a queue label is used once: smoke2 and smoke3 repeat a failed rehearsal
d316-main | d316-r2) STUDY=316 ;;
v319-main | v319-r2) STUDY=319 ;;
*)
    echo "OUT must be smoke, smoke2, smoke3, d316-main, d316-r2, v319-main or v319-r2 (got '$OUT')" >&2
    exit 2
    ;;
esac
DRY="${KIT_DRYRUN:-0}"
export KIT_DRYRUN="$DRY"
ROOT="$HERE"
if [ "$DRY" = 1 ]; then ROOT="${KIT_OUT_ROOT:?a dry run needs KIT_OUT_ROOT}"; fi
O="$ROOT/$OUT"

(cd "$HERE" && sha256sum --quiet -c SHA256SUMS) || {
    echo "the kit differs from SHA256SUMS: a partial copy or an edit" >&2
    exit 2
}
KIT_SHA="$(sha256sum SHA256SUMS | cut -d' ' -f1)"
export KIT_SHA KIT_ROOT="$ROOT"
if [ "$DRY" != 1 ]; then
    open_pins="$(env | grep -E '^KIT_[A-Z0-9_]+=PENDING$' | cut -d= -f1 | sort | tr '\n' ' ' || true)"
    if [ -n "$open_pins" ]; then
        echo "refused: pins are not filled in yet (fill.py pypi): $open_pins" >&2
        exit 2
    fi
fi
mkdir -p "$O"

allowed="$(sed -n 's/^Cpus_allowed_list:[[:space:]]*//p' /proc/self/status)"
lane="${HUMEM_HOST_LANE:-}"
cpus="${HUMEM_HOST_CPUS:-}"
if [ "$DRY" != 1 ]; then
    if [ -z "$cpus" ] || [ "$allowed" != "$cpus" ] || [ "$(nproc)" != 2 ] || ! [[ "$lane" =~ ^(compare[1-4]|timed)$ ]]; then
        printf 'refused: Cpus_allowed_list=%s HUMEM_HOST_CPUS=%s HUMEM_HOST_LANE=%s nproc=%s; this study needs the two cores of a laptop compare lane (compare1 to compare4)\n' \
            "$allowed" "$cpus" "$lane" "$(nproc)" | tee "$O/REFUSED.txt" >&2
        exit 5
    fi
fi

if [ -f "$O/kit.sha256" ] && [ "$(cat "$O/kit.sha256")" != "$KIT_SHA" ]; then
    echo "$O holds results of another version of this kit: they are not mixed" >&2
    exit 2
fi
case "$OUT" in
d316-r2 | v319-r2)
    first="$ROOT/${OUT%-r2}-main/verdict.json"
    if [ ! -f "$first" ] || ! grep -q '"rerun_allowed": true' "$first"; then
        echo "$OUT is only for a finished ${OUT%-r2}-main that did not read every figure" >&2
        exit 2
    fi
    ;;
esac
if [ "$STUDY" != smoke ] && ! find "$ROOT" -mindepth 2 -maxdepth 2 -path '*/smoke*/PASS-*' -exec grep -lxF -- "$KIT_SHA" {} + 2>/dev/null | grep -q .; then
    echo "no passed rehearsal of this kit below $ROOT: queue OUT=smoke first" >&2
    exit 4
fi

# the run's time limit is KIT_MAX_SECONDS (config.env), not a time of day; no round starts that is not expected to end 15 minutes before it
now="$(date +%s)"
if [ "$DRY" = 1 ] || [ "$STUDY" = smoke ]; then
    KIT_DEADLINE=0
else
    KIT_DEADLINE=$((now + KIT_MAX_SECONDS - 900))
fi
export KIT_DEADLINE
rm -f "$O/analysis.txt"
printf '%s\n' "$KIT_SHA" >"$O/kit.sha256"
if [ "$STUDY" = smoke ]; then rm -rf -- "$O/raw" "$O/db" "$O/extension.json" "$O"/PASS-*; fi

{
    printf 'started %s\nhost %s\nkernel %s\nlabel %s\nstudy %s\nkit %s\ndry %s\n' "$(date -Is)" "$(hostname)" "$(uname -srm)" "$OUT" "$STUDY" "$KIT_SHA" "$DRY"
    printf 'uv %s\nnproc %s\nCpus_allowed_list %s\n' "$(uv --version)" "$(nproc)" "$allowed"
    printf 'HUMEM_HOST_LANE=%s HUMEM_HOST_CPUS=%s HUMEM_HOST_LANE_CLASS=%s HUMEM_HOST_CELL_CLASS=%s\n' "$lane" "$cpus" "${HUMEM_HOST_LANE_CLASS:-}" "${HUMEM_HOST_CELL_CLASS:-}"
    printf 'KIT_DEADLINE %s\n' "$KIT_DEADLINE"
    printf 'no_turbo %s\ngovernor %s\n' "$(cat /sys/devices/system/cpu/intel_pstate/no_turbo 2>/dev/null || echo unread)" "$(cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor 2>/dev/null || echo unread)"
    grep -E 'MemTotal|MemAvailable' /proc/meminfo
    grep -m1 'model name' /proc/cpuinfo
    env | grep -E '^KIT_' | sort | sed 's/^/effective /'
} >>"$O/env.txt"

UVRUN=(uv run --no-project --python "$KIT_PYTHON" --with "numpy==$KIT_NUMPY" --with "pyarrow==$KIT_PYARROW" --with "pandas==$KIT_PANDAS" --with "JPype1==$KIT_JPYPE")
# the environment comes from the uv cache that was filled when the kit was made; the network is only used if the cache has lost it
if (cd / && UV_OFFLINE=1 "${UVRUN[@]}" python -I -c 'import numpy, pyarrow, pandas, jpype') >>"$O/env.txt" 2>&1; then
    export UV_OFFLINE=1
elif ! (cd / && "${UVRUN[@]}" python -I -c 'import numpy, pyarrow, pandas, jpype') >>"$O/env.txt" 2>&1; then
    echo "the Python environment cannot be built (see $O/env.txt)" >&2
    exit 4
fi
STUDYPY=("${UVRUN[@]}" python -I -B "$HERE/study.py")

trap 'exit 143' TERM INT HUP

if [ "$DRY" != 1 ]; then
    free_gb="$(df -BG --output=avail "$HERE" | tail -n 1 | tr -dc '0-9')"
    avail_gb="$(awk '/^MemAvailable:/{printf "%d", $2 / 1048576}' /proc/meminfo)"
    if [ "$free_gb" -lt "$KIT_MIN_FREE_GB" ] || [ "$avail_gb" -lt "$KIT_MIN_AVAIL_GB" ]; then
        echo "too little room: ${free_gb} GB free disk (need $KIT_MIN_FREE_GB), ${avail_gb} GB available memory (need $KIT_MIN_AVAIL_GB)" >&2
        exit 2
    fi
    "${STUDYPY[@]}" noise-fresh >>"$O/env.txt" || {
        echo "the interference sampler laptop-noise.service has no fresh sample (see $O/env.txt)" >&2
        exit 2
    }
    "${STUDYPY[@]}" trees >>"$O/env.txt" || {
        echo "an unzipped wheel differs from its pin (see $O/env.txt)" >&2
        exit 4
    }
    if [ -e "$HOME/build-scratch/.laptop-quiet" ]; then echo "note: $HOME/build-scratch/.laptop-quiet exists (a heavy job asked for quiet)" | tee -a "$O/env.txt"; fi
    exec 9>>"$HOME/build-scratch/laptop-timed-${cpus//,/-}.lock"
    flock -w 1800 9 || {
        echo "refused: another timed runner holds $HOME/build-scratch/laptop-timed-${cpus//,/-}.lock" >&2
        exit 2
    }
    # the Worker confines the desktop to cores 0-3 before this job starts (humem-ops#633); the measurement needs it, so it is checked
    "${STUDYPY[@]}" confined >>"$O/env.txt" || {
        echo "the desktop is not confined to cores 0-3: is desktop_cpus set in the Worker's worker.toml? (see $O/env.txt)" >&2
        exit 4
    }
    seconds="$KIT_MAX_SECONDS"
    if [ "$STUDY" = smoke ] && [ "$seconds" -gt "$KIT_SMOKE_SECONDS" ]; then seconds="$KIT_SMOKE_SECONDS"; fi
else
    seconds=600
fi
if [ "$STUDY" = smoke ]; then export KIT_SCALE=smoke; else export KIT_SCALE=full; fi
if [ "$DRY" = 1 ]; then export KIT_SCALE=dry KIT_ROUNDS=12 KIT_MAXR=14; fi

rc=0
timeout --kill-after=30 "$seconds" "${STUDYPY[@]}" run "$STUDY" "$O" 2>&1 | tee -a "$O/log.txt" || rc=$?
if [ "$DRY" != 1 ]; then "${STUDYPY[@]}" widened >>"$O/env.txt" || true; fi
if [ "$STUDY" = smoke ] && [ -f "$O/verdict.json" ] && { [ "$rc" = 0 ] || [ "$rc" = 3 ] || [ "$rc" = 6 ]; }; then
    # a unit passes the rehearsal on its own: the studies skip a unit that did not
    passed=0
    for u in d316 n100 n1m j1m; do
        if grep -q "\"$u\": true" "$O/verdict.json"; then
            printf '%s\n' "$KIT_SHA" >"$O/PASS-$u"
            passed=$((passed + 1))
        fi
    done
    echo "rehearsal: $passed of 4 units passed" | tee -a "$O/log.txt"
    if [ "$passed" = 4 ]; then rc=0; else rc=6; fi
fi
printf 'finished %s rc %s\n' "$(date -Is)" "$rc" >>"$O/env.txt"
rm -rf -- "$O/db"
if [ -f "$O/analysis.txt" ]; then cat "$O/analysis.txt"; fi
echo "exit $rc: report in $O/analysis.txt"
exit "$rc"
