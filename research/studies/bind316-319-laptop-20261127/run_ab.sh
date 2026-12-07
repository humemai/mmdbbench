#!/usr/bin/env bash
# bind316-319: two small timed measurements of the Python bindings on the laptop (ArcadeData/arcadedb-python #316 and #319).
# The questions, arms, figures and rules are in PREREG-316.md and PREREG-319.md.
# The laptop's Worker runs `bash ./run_ab.sh` here on the lane compare1 with OUT=<label>; output in night.log. Labels, in queue order:
#   smoke       every unit and arm at tiny sizes, two rounds, with the desktop confinement. Never a result. Writes smoke/PASS-<unit>.
#   d316-main   #316 (d316-r2: the one declared rerun, after a d316-main that did not read every figure)
#   v319-main   #319 (v319-r2: the same for #319)
# From the start of a run the desktop (code, chrome, claude) is held on cores 0-3 by the user unit bindmeas-confine; it is released when
# the run ends, and by 07:00 KST at the latest (RuntimeMaxSec of that unit). A timed run starts only between 20:00 and 06:30 KST.
# Exit: 0 read, 2 usage, a changed kit, outside the night window or a failed preflight, 3 a figure is INVALID or WEAK, 4 identity, wheel,
# confinement or rehearsal failure, 5 not confined to the lane's cores, 6 a failed cell or a wrong answer, 124 time limit.
# BIND_DRYRUN=1 runs the orchestration, the cells and the report with a stand-in package in standin/ and no host checks: it tests the kit
# and measures nothing (needs BIND_OUT_ROOT).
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
DRY="${BIND_DRYRUN:-0}"
ROOT="$HERE"
if [ "$DRY" = 1 ]; then ROOT="${BIND_OUT_ROOT:?a dry run needs BIND_OUT_ROOT}"; fi
O="$ROOT/$OUT"

(cd "$HERE" && sha256sum --quiet -c SHA256SUMS) || {
    echo "the kit differs from SHA256SUMS: a partial copy or an edit" >&2
    exit 2
}
BIND_KIT="$(sha256sum SHA256SUMS | cut -d' ' -f1)"
export BIND_KIT BIND_ROOT="$ROOT"
mkdir -p "$O"

allowed="$(sed -n 's/^Cpus_allowed_list:[[:space:]]*//p' /proc/self/status)"
lane="${HUMEM_HOST_LANE:-}"
cpus="${HUMEM_HOST_CPUS:-}"
if [ "$DRY" != 1 ]; then
    if [ -z "$cpus" ] || [ "$allowed" != "$cpus" ] || [ "$(nproc)" != 2 ] || [[ "$lane" != compare1 && "$lane" != timed ]]; then
        printf 'refused: Cpus_allowed_list=%s HUMEM_HOST_CPUS=%s HUMEM_HOST_LANE=%s nproc=%s; this study needs the two cores of the laptop lane compare1\n' \
            "$allowed" "$cpus" "$lane" "$(nproc)" | tee "$O/REFUSED.txt" >&2
        exit 5
    fi
fi

if [ -f "$O/kit.sha256" ] && [ "$(cat "$O/kit.sha256")" != "$BIND_KIT" ]; then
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
if [ "$STUDY" != smoke ] && ! find "$ROOT" -mindepth 2 -maxdepth 2 -path '*/smoke*/PASS-*' -exec grep -lxF -- "$BIND_KIT" {} + 2>/dev/null | grep -q .; then
    echo "no passed rehearsal of this kit below $ROOT: queue OUT=smoke first" >&2
    exit 4
fi

# the night window: the end is the next 07:00 (this host runs on KST)
now="$(date +%s)"
hour="$(date +%-H)"
if [ "$hour" -ge 20 ]; then
    night_end="$(date -d 'tomorrow 07:00' +%s)"
elif [ "$hour" -lt 7 ]; then
    night_end="$(date -d 'today 07:00' +%s)"
else
    night_end=0
fi
if [ "$STUDY" != smoke ] && [ "$DRY" != 1 ]; then
    if [ "$night_end" = 0 ] || [ $((night_end - now)) -lt 1800 ]; then
        echo "refused: a timed run starts between 20:00 and 06:30 KST (now $(date '+%F %T'))" >&2
        exit 2
    fi
fi
deadline="$night_end"
if [ -n "${NIGHT_DEADLINE:-}" ] && { [ "$deadline" = 0 ] || [ "$NIGHT_DEADLINE" -lt "$deadline" ]; }; then deadline="$NIGHT_DEADLINE"; fi
if [ "$DRY" = 1 ] || [ "$STUDY" = smoke ]; then
    BIND_DEADLINE=0
else
    BIND_DEADLINE=$((deadline - 600)) # the last round is expected to end 10 minutes before the release of the desktop
fi
export BIND_DEADLINE
rm -f "$O/analysis.txt"
printf '%s\n' "$BIND_KIT" >"$O/kit.sha256"
if [ "$STUDY" = smoke ]; then rm -rf -- "$O/raw" "$O/db" "$O/extension.json" "$O"/PASS-*; fi

{
    printf 'started %s\nhost %s\nkernel %s\nlabel %s\nstudy %s\nkit %s\ndry %s\n' "$(date -Is)" "$(hostname)" "$(uname -srm)" "$OUT" "$STUDY" "$BIND_KIT" "$DRY"
    printf 'uv %s\nnproc %s\nCpus_allowed_list %s\n' "$(uv --version)" "$(nproc)" "$allowed"
    printf 'HUMEM_HOST_LANE=%s HUMEM_HOST_CPUS=%s HUMEM_HOST_LANE_CLASS=%s HUMEM_HOST_CELL_CLASS=%s\n' "$lane" "$cpus" "${HUMEM_HOST_LANE_CLASS:-}" "${HUMEM_HOST_CELL_CLASS:-}"
    printf 'night_end %s NIGHT_DEADLINE %s BIND_DEADLINE %s\n' "$night_end" "${NIGHT_DEADLINE:-}" "$BIND_DEADLINE"
    printf 'no_turbo %s\ngovernor %s\n' "$(cat /sys/devices/system/cpu/intel_pstate/no_turbo 2>/dev/null || echo unread)" "$(cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor 2>/dev/null || echo unread)"
    grep -E 'MemTotal|MemAvailable' /proc/meminfo
    grep -m1 'model name' /proc/cpuinfo
    env | grep -E '^BIND_' | sort | sed 's/^/effective /'
} >>"$O/env.txt"

UVRUN=(uv run --no-project --python "$BIND_PYTHON" --with "numpy==$BIND_NUMPY" --with "pyarrow==$BIND_PYARROW" --with "pandas==$BIND_PANDAS" --with "JPype1==$BIND_JPYPE")
# the environment comes from the uv cache that was filled when the kit was made; the network is only used if the cache has lost it
if (cd / && UV_OFFLINE=1 "${UVRUN[@]}" python -I -c 'import numpy, pyarrow, pandas, jpype') >>"$O/env.txt" 2>&1; then
    export UV_OFFLINE=1
elif ! (cd / && "${UVRUN[@]}" python -I -c 'import numpy, pyarrow, pandas, jpype') >>"$O/env.txt" 2>&1; then
    echo "the Python environment cannot be built (see $O/env.txt)" >&2
    exit 4
fi
STUDYPY=("${UVRUN[@]}" python -I -B "$HERE/study.py")

CONFINE_UNIT=bindmeas-confine
confined_by_us=0
release() {
    if [ "$confined_by_us" = 1 ]; then
        confined_by_us=0
        systemctl --user stop "$CONFINE_UNIT" 2>>"$O/env.txt" || true
        {
            printf 'desktop released %s\n' "$(date -Is)"
            journalctl --user -u "$CONFINE_UNIT" --since "@$now" --no-pager 2>/dev/null | tail -n 12
            "${STUDYPY[@]}" widened || true
        } >>"$O/env.txt"
    fi
}
trap release EXIT
trap 'exit 143' TERM INT HUP

if [ "$DRY" != 1 ]; then
    free_gb="$(df -BG --output=avail "$HERE" | tail -n 1 | tr -dc '0-9')"
    avail_gb="$(awk '/^MemAvailable:/{printf "%d", $2 / 1048576}' /proc/meminfo)"
    if [ "$free_gb" -lt "$BIND_MIN_FREE_GB" ] || [ "$avail_gb" -lt "$BIND_MIN_AVAIL_GB" ]; then
        echo "too little room: ${free_gb} GB free disk (need $BIND_MIN_FREE_GB), ${avail_gb} GB available memory (need $BIND_MIN_AVAIL_GB)" >&2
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
    exec 9>>"$HOME/build-scratch/laptop-timed.lock"
    flock -w 1800 9 || {
        echo "refused: another timed runner holds $HOME/build-scratch/laptop-timed.lock" >&2
        exit 2
    }
    if [ "$night_end" != 0 ]; then
        limit=$((night_end - $(date +%s)))
        if [ "$STUDY" = smoke ] && [ "$limit" -gt "$BIND_SMOKE_SECONDS" ]; then limit="$BIND_SMOKE_SECONDS"; fi
        "${STUDYPY[@]}" other-confine >>"$O/env.txt" || {
            echo "refused: the desktop is already confined by something else (see $O/env.txt)" >&2
            exit 4
        }
        start_confine() {
            systemctl --user reset-failed "$CONFINE_UNIT" 2>/dev/null || true
            systemd-run --user --unit="$CONFINE_UNIT" --collect --property=RuntimeMaxSec="$limit" --property=TimeoutStopSec=120 \
                --setenv=CONFINE_CPUS=0-3 --setenv=PATH="$HOME/.local/bin:/usr/bin:/bin" --setenv=UV_OFFLINE=1 \
                --setenv=CONFINE_RUN="uv run --project $BIND_HUMEMOPS --no-sync python" \
                "$BIND_HUMEMOPS/deploy/laptop/confine-desktop.sh" --apply --name code --name chrome --name claude >>"$O/env.txt" 2>&1
        }
        confined_by_us=1
        start_confine || true
        sleep 5
        if ! systemctl --user is-active --quiet "$CONFINE_UNIT"; then
            # a record left open by a hard kill refuses a new confinement: put its affinities back once and try again
            echo "the confinement did not stay up; restoring an open record and trying once more" >>"$O/env.txt"
            CONFINE_RUN="uv run --project $BIND_HUMEMOPS --no-sync python" "$BIND_HUMEMOPS/deploy/laptop/confine-desktop.sh" --restore >>"$O/env.txt" 2>&1 || true
            start_confine || true
            sleep 5
        fi
        if ! systemctl --user is-active --quiet "$CONFINE_UNIT" || ! "${STUDYPY[@]}" confined >>"$O/env.txt"; then
            journalctl --user -u "$CONFINE_UNIT" --since "@$now" --no-pager 2>/dev/null | tail -n 30 >>"$O/env.txt"
            echo "the desktop could not be confined to cores 0-3 (see $O/env.txt)" >&2
            exit 4
        fi
        printf 'desktop confined %s, released at the latest after %s s\n' "$(date -Is)" "$limit" >>"$O/env.txt"
    else
        echo "rehearsal outside the night window: the desktop is not confined" | tee -a "$O/env.txt"
    fi
    seconds="$BIND_MAX_SECONDS"
    if [ "$night_end" != 0 ] && [ $((night_end - $(date +%s))) -lt "$seconds" ]; then seconds=$((night_end - $(date +%s) + 300)); fi
    if [ "$STUDY" = smoke ] && [ "$seconds" -gt "$BIND_SMOKE_SECONDS" ]; then seconds="$BIND_SMOKE_SECONDS"; fi
else
    seconds=600
fi
if [ "$STUDY" = smoke ]; then export BIND_SCALE=smoke; else export BIND_SCALE=full; fi
if [ "$DRY" = 1 ]; then export BIND_SCALE=smoke BIND_ROUNDS=12 BIND_MAXR=14; fi

rc=0
timeout --kill-after=30 "$seconds" "${STUDYPY[@]}" run "$STUDY" "$O" 2>&1 | tee -a "$O/log.txt" || rc=$?
release
if [ "$STUDY" = smoke ] && [ -f "$O/verdict.json" ] && { [ "$rc" = 0 ] || [ "$rc" = 3 ] || [ "$rc" = 6 ]; }; then
    # a unit passes the rehearsal on its own: the studies skip a unit that did not
    passed=0
    for u in d316 n100 n1m j1m; do
        if grep -q "\"$u\": true" "$O/verdict.json"; then
            printf '%s\n' "$BIND_KIT" >"$O/PASS-$u"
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
