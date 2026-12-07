#!/usr/bin/env bash
# REMOVE WHEN: the 26.12.1 pre-release regression triage is closed. rwrange-bisect-20261201: timed bisect of the indexed range query slowdown
# 0f3bb2238c..1527488fb5 (README.md): w0-longwarm (LongWarmRange.java, A against B), then one MinMaxSqlWarm.java stage per adjacent pair of arms.
# A copy of ../rwbisect-1527488fb5-20261201/run_ab.sh, changed only in this header and in the choice of stages by OUT label (OUT=warm, OUT=bisect). Started by the laptop Worker as `bash ./run_ab.sh` with OUT=<out> on lane compare1 (HUMEM_HOST_CPUS 6,7).
# What it times: each stage of stages.tsv as one pair, ref against test (arms.tsv), run1.sh containers, -Xmx2g, cap 3g, nice 0, JDK 25; the sweep's
# ABBA (even rounds ref then test, odd rounds test then ref), rounds 0..rounds0, then +2 until every keyed figure has `want` clean pairs, at most `max`.
# Scoring (score_bisect.py): the sweep's ab_jsonl.py, tools/ab.py --noise (the laptop A/A noise file) and score.py's rule (REGRESSION: >= 10 clean
# pairs, CI above 1, ratio >= 1.05).
# Guard (the block of ../night4-tv169-lanesum-20261201/run_ab.sh): refuses unless the unit is pinned to a lane of 2 cpus (exit 5); takes
# ~/build-scratch/laptop-timed.lock exclusively for the whole study on fd 9 (agents' builds take it shared; refused after 30 min, exit 6); refuses
# unless lanes_idle.py says every other laptop lane is idle and no other job runs (exit 6); checks SHA256SUMS (programs and drivers) and arms.lock
# (engine jar of every arm, written by build_arms.sh), exit 2 on a difference; throttle counters of the lane cpus go to env.txt at the start and
# the end, and every run's .meta has its throttle_ms and package temperature. night_gate (quiet and thermal gates) runs before every timed run.
# Resumable: a finished run (.txt and .meta) is skipped; exit 75 at NIGHT_DEADLINE (default 6 h after the start); exit 0 when every stage is done
# and scored; exit 1 when a run fails 3 times in a row.
# Dry run (no timing claim): RWB_DRY=1 [RWB_DRY_CORES=14-15] [RWB_ROUNDS=3 (rounds 0..3, no top-up)] [RWB_STAGES=a,b] OUT=dry bash run_ab.sh
#   skips the lane pin check, the lock and the lane check's refusal (the lane check still runs and is recorded), and the gates (NIGHT_DRY=1);
#   cores of a dry run must be within 12-15.
set -u
H=$(cd "$(dirname "$0")" && pwd); R=$(dirname "$H")
OUT=${OUT:-main}; case $OUT in /*) O=$OUT;; *) O=$H/$OUT;; esac; mkdir -p "$O"
DRY=${RWB_DRY:-0}
# the OUT label picks the stages unless RWB_STAGES is given: warm = the long-warm stage only, bisect = every stage but it, anything else = all
if [ -z "${RWB_STAGES:-}" ]; then
    case ${O##*/} in
        warm) RWB_STAGES=w0-longwarm ;;
        bisect) RWB_STAGES=$(awk -F'\t' '!/^#/ && NF >= 16 && $1 !~ /^w0-/ {printf "%s%s", s, $1; s = ","}' "$H/stages.tsv") ;;
    esac
fi
export NIGHT_DEADLINE=${NIGHT_DEADLINE:-$(( $(date +%s) + 6 * 3600 ))}
[ "$DRY" = 1 ] && export NIGHT_DRY=1
# shellcheck disable=SC1091
. "$R/laptop-night-queue-20261022/night_lib.sh"
SW=$R/regression-sweep-66e6cadca0-20261021

expand() { local part a b; for part in ${1//,/ }; do a=${part%-*}; b=${part#*-}; seq "$a" "$b"; done | tr '\n' ' '; }
allowed="$(sed -n 's/^Cpus_allowed_list:[[:space:]]*//p' /proc/self/status)"
lane="${HUMEM_HOST_LANE:-}"
cpus="${HUMEM_HOST_CPUS:-}"
if [ "$DRY" = 1 ]; then
    CORES=${RWB_DRY_CORES:-14-15}
    for c in $(expand "$CORES"); do
        [ "$c" -ge 12 ] && [ "$c" -le 15 ] || { echo "refused: a dry run runs on cores 12-15 only, not $CORES" >&2; exit 5; }
    done
else
    if [ -z "$cpus" ] || [ "$(expand "$allowed")" != "$(expand "$cpus")" ] || [ "$(nproc)" != 2 ]; then
        printf 'refused: Cpus_allowed_list=%s HUMEM_HOST_CPUS=%s HUMEM_HOST_LANE=%s nproc=%s; the study needs a lane of 2 cpus\n' \
            "$allowed" "$cpus" "$lane" "$(nproc)" | tee "$O/REFUSED.txt" >&2
        exit 5
    fi
    CORES=$(expand "$cpus" | sed 's/ *$//; s/ /,/g')
fi
CPUS_LIST=$(expand "$CORES")

throttle() {
    local c d
    for c in $CPUS_LIST; do
        d=/sys/devices/system/cpu/cpu$c/thermal_throttle
        printf 'throttle %s cpu%s core %s package %s core_ms %s package_ms %s\n' "$1" "$c" \
            "$(cat "$d/core_throttle_count" 2>/dev/null || echo unknown)" "$(cat "$d/package_throttle_count" 2>/dev/null || echo unknown)" \
            "$(cat "$d/core_throttle_total_time_ms" 2>/dev/null || echo unknown)" "$(cat "$d/package_throttle_total_time_ms" 2>/dev/null || echo unknown)"
    done
}
thr() { local c s=0 v; for c in $CPUS_LIST; do v=$(cat "/sys/devices/system/cpu/cpu$c/thermal_throttle/core_throttle_total_time_ms" 2>/dev/null || echo 0); s=$((s + v)); done; echo "$s"; }
pkg_temp() { local z; for z in /sys/class/thermal/thermal_zone*; do [ "$(cat "$z/type")" = x86_pkg_temp ] && { echo $(($(cat "$z/temp") / 1000)); return; }; done; echo NA; }
lanes_check() {
    local units
    units="$(systemctl --user list-units --state=active --no-legend --plain 'humem-job-*' 2>/dev/null | awk '{print $1}' | tr '\n' ' ')"
    printf 'lane check %s at %s, lane %s, unit %s\n' "$1" "$(date -u +%FT%TZ)" "${lane:-none}" "${HUMEMOPS_JOB:-none}"
    # shellcheck disable=SC2086
    (cd "$HOME/.local/share/controlplane/app/current" && UV_NO_SYNC=1 UV_NO_DEV=1 uv run controlplane worker status --json) |
        uv run --no-project python -I "$H/lanes_idle.py" "$lane" "${HUMEMOPS_JOB:-}" $units
}

# --- one timed study at a time ---
if [ "$DRY" != 1 ]; then
    exec 9>>"$HOME/build-scratch/laptop-timed.lock"
    flock -w 1800 9 || {
        echo "refused: $HOME/build-scratch/laptop-timed.lock stayed held for 30 minutes (another timed study or a heavy build)" | tee "$O/REFUSED.txt" >&2
        exit 6
    }
fi
lrc=0
lanes_check start >"$O/lanes-start.txt" 2>&1 || lrc=$?
if [ "$lrc" != 0 ]; then
    if [ "$DRY" != 1 ]; then
        { printf 'refused: one timed study at a time, and the lane check answered %s:\n' "$lrc"; cat "$O/lanes-start.txt"; } | tee "$O/REFUSED.txt" >&2
        exit 6
    fi
    printf 'dry run: the lane check answered %s (a real run would refuse here), see lanes-start.txt\n' "$lrc" >>"$O/env.txt"
fi
# --- end of the guard ---

# the pins: programs and drivers unchanged since the kit was committed, and every arm's engine jar as build_arms.sh recorded it
(cd "$R" && sha256sum --quiet -c "$H/SHA256SUMS") || { echo "a program or driver differs from SHA256SUMS" | tee "$O/REFUSED.txt" >&2; exit 2; }
[ -s "$H/arms.lock" ] || { echo "no arms.lock: run build_arms.sh first" | tee "$O/REFUSED.txt" >&2; exit 2; }
declare -A LIB FLAGS
USED=" $(awk -F'\t' '!/^#/ && NF >= 16 {print $1 " " $15 " " $16}' "$H/stages.tsv" | while read -r st r t; do
    [ -z "${RWB_STAGES:-}" ] || case ",$RWB_STAGES," in *",$st,"*) ;; *) continue;; esac; echo "$r $t"; done | tr '\n' ' ') "
ARMS=()
while IFS=$'\t' read -r label full lib flags _why; do
    case $label in ''|'#'*) continue;; esac
    case "$USED" in *" $label "*) ;; *) continue;; esac
    L=${lib//\$HOME/$HOME}
    E=$(ls "$L"/arcadedb-engine-*.jar 2>/dev/null | grep -vE 'sources|tests' | head -1)
    [ -n "$E" ] || { echo "no engine jar for arm $label in $L" | tee "$O/REFUSED.txt" >&2; exit 2; }
    want=$(awk -F'\t' -v l="$label" -v c="$full" '$1 == l && $2 == c {print $3}' "$H/arms.lock")
    [ -n "$want" ] && [ "$(sha256sum "$E" | cut -c1-64)" = "$want" ] || { echo "engine jar of arm $label differs from arms.lock" | tee "$O/REFUSED.txt" >&2; exit 2; }
    LIB[$label]=$L; FLAGS[$label]=$flags; ARMS+=("$label")
done < "$H/arms.tsv"
for a in $USED; do [ -n "${LIB[$a]:-}" ] || { echo "arm $a of stages.tsv is not in arms.tsv" | tee "$O/REFUSED.txt" >&2; exit 2; }; done

{
    printf 'started %s\nhost %s\nkernel %s\nout %s\ndry %s\ncores %s\narms %s\n' "$(date -Is)" "$(hostname)" "$(uname -srm)" "$OUT" "$DRY" "$CORES" "${ARMS[*]}"
    printf 'stages %s\n' "${RWB_STAGES:-all}"
    printf 'nproc %s\nCpus_allowed_list %s\n' "$(nproc)" "$allowed"
    printf 'HUMEM_HOST_LANE=%s HUMEM_HOST_CPUS=%s HUMEM_HOST_LANE_CLASS=%s HUMEM_HOST_MEMORY_GB=%s NIGHT_DEADLINE=%s\n' \
        "$lane" "$cpus" "${HUMEM_HOST_LANE_CLASS:-}" "${HUMEM_HOST_MEMORY_GB:-}" "$NIGHT_DEADLINE"
    printf 'governor %s\nno_turbo %s\npkg_c %s\n' "$(cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor 2>/dev/null || echo unknown)" \
        "$(cat /sys/devices/system/cpu/intel_pstate/no_turbo 2>/dev/null || echo unknown)" "$(pkg_temp)"
    printf 'power_online %s\n' "$(cat /sys/class/power_supply/A*/online 2>/dev/null | tr '\n' ' ')"
    grep -m1 'model name' /proc/cpuinfo
    cat "$H/arms.lock"
    throttle start
} >>"$O/env.txt"

score() { uv run --no-project python -I "$H/score_bisect.py" "$H" "$O" >"$O/score.log" 2>&1 || echo "scoring failed (see $O/score.log)" >&2; }
finish() { throttle end >>"$O/env.txt"; lanes_check end >"$O/lanes-end.txt" 2>&1 || true; printf 'finished %s rc %s pkg_c %s\n' "$(date -Is)" "$1" "$(pkg_temp)" >>"$O/env.txt"; exit "$1"; }

# one run: ARM ROUND; 0 = done or already done, 1 = failed (no figure line, crash, timeout, gate gave up)
one() {
    local a=$1 k=$2 f=$S/$1.$2 t0 p0 m0
    [ -s "$f.txt" ] && [ -s "$f.meta" ] && return 0
    night_gate || return 1
    t0=$(date +%s.%N); p0=$(pkg_temp); m0=$(thr)
    (
        export CORES NICE=0 XMX MEM TMO GATE_WAIT=1800
        for kv in "${ENVS[@]}"; do [ "$kv" = - ] || export "$kv"; done
        [ "${FLAGS[$a]}" = - ] || export JVMFLAGS="${JVMFLAGS:+$JVMFLAGS }${FLAGS[$a]}"
        # shellcheck disable=SC2086
        "$SW/run1.sh" "$PROG" "${LIB[$a]}" "$JDK" "$f" $ARGS >/dev/null 2>&1
    )
    if ! grep -q '^# exit 0' "$f.txt" 2>/dev/null || ! grep -qE "$OKRE" "$f.txt"; then
        [ -e "$f.txt" ] && mv "$f.txt" "$f.failed.$(date +%s)"
        rm -f "$f.raw" "$f.stderr"
        echo "$(date +%T) $STAGE $a round $k FAILED"
        return 1
    fi
    echo "{\"t0\": $t0, \"t1\": $(date +%s.%N), \"pkg_c\": $( [ "$p0" = NA ] && echo null || echo "$p0"), \"throttle_ms\": $(( $(thr) - m0 ))}" >"$f.meta"
    echo "$(date +%T) $STAGE $a round $k done"
}
# one round K of the current stage: ref then test on even rounds, test then ref on odd ones (ABBA)
round() {
    local k=$1 a tries
    [ "$(date +%s)" -ge "$NIGHT_DEADLINE" ] && { echo "$(date +%T) deadline: $STAGE round $k not started (resumable)"; score; finish 75; }
    if [ $((k % 2)) = 0 ]; then set -- "$REF" "$TEST"; else set -- "$TEST" "$REF"; fi
    for a in "$@"; do
        tries=0
        until one "$a" "$k"; do
            [ "$(date +%s)" -ge $((NIGHT_DEADLINE + 1800)) ] && { echo "$(date +%T) deadline + 30 min: $STAGE $a round $k dropped (resumable)"; score; finish 75; }
            tries=$((tries + 1))
            [ "$tries" -ge 3 ] && { echo "$(date +%T) $STAGE $a round $k failed 3 times: stop"; score; finish 1; }
            [ "$DRY" = 1 ] || sleep 60
        done
    done
}
minclean() { cat "$S/minclean.txt" 2>/dev/null || echo 0; }

while IFS=$'\t' read -r STAGE PROGREL ARGS ENVSTR JDK N0 WANT NMAX TMO XMX MEM OKRE _KEYRE _COLS REF TEST; do
    case $STAGE in ''|'#'*) continue;; esac
    [ -z "${RWB_STAGES:-}" ] || case ",$RWB_STAGES," in *",$STAGE,"*) ;; *) continue;; esac
    [ "$ARGS" = - ] && ARGS=""
    PROG=$R/$PROGREL
    IFS=';' read -ra ENVS <<<"$ENVSTR"
    N=${RWB_ROUNDS:-$N0}; MAX=${RWB_ROUNDS:-$NMAX}
    S=$O/$STAGE-jdk$JDK; mkdir -p "$S"
    echo "$(date +%T) == $STAGE jdk$JDK: $REF against $TEST, rounds 0..$N, then +2 up to $MAX until $WANT clean pairs"
    for k in $(seq 0 "$N"); do round "$k"; done
    score; k=$N
    while [ "$k" -lt "$MAX" ] && [ "$(minclean)" -lt "$WANT" ]; do
        round $((k + 1)); [ $((k + 2)) -le "$MAX" ] && round $((k + 2)); k=$((k + 2)); score
    done
done <"$H/stages.tsv"
score
echo "ALLDONE $O"
finish 0
