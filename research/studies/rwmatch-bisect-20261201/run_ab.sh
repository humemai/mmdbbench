#!/usr/bin/env bash
# REMOVE WHEN: the commit is named on ArcadeData/arcadedb#13766 or the question is dropped. rwmatch-bisect-20261201: timed bisect of the second
# slowdown of SQL MATCH while:/maxDepth:, 8964e4f3ce..1527488fb5 (README.md, which holds the rules). Started by the laptop Worker as
# `bash ./run_ab.sh` with OUT=smoke or OUT=main on lane compare1 (cpus 6,7). The guard and the pairing are those of
# ../rwrange-bisect-20261201/run_ab.sh; the stages come from plan.py, one at a time, from the results so far.
# OUT=smoke: every arm's library once on a small graph (it loads, it answers, answers equal 8964e4f3ce's), then one small pair through
#   score.py and plan.py; writes smoke/PASS. No timing claim.
# OUT=main*: refuses (exit 2) unless smoke/PASS matches the kit. Asks plan.py for a stage, runs it (rounds 0..12, then +2 until the primary
#   figure has 10 clean pairs, at most 22; ABBA), scores it, asks again, until plan.py says DONE or the budget of timed running
#   (BUDGET_S, default 14400 s, kept in <out>/budget.used across restarts) is spent. A stage is not started with under 720 s left.
# Exit: 0 finished (SUMMARY.md holds the verdict; also when the budget ends), 1 a run failed 3 times in a row or scoring failed, 2 a sum, a pin,
#   an input, or the smoke gate is wrong, 5 not confined to a lane of 2 cpus, 6 another timed study or job runs.
# Dry run (no timing claim): RWM_DRY=1 [RWM_DRY_CORES=14-15] OUT=smoke bash run_ab.sh: skips the lane pin check, the lock, the lane check's
#   refusal, and the gates; cores within 12-15. The smoke/PASS it writes is marked dry and does not open OUT=main.
set -u
H=$(cd "$(dirname "$0")" && pwd); R=$(dirname "$H")
OUT=${OUT:-smoke}
case $OUT in smoke|main*) ;; *) echo "OUT must be smoke or main* (got '$OUT')" >&2; exit 2;; esac
O=$H/$OUT; mkdir -p "$O"
DRY=${RWM_DRY:-0}
BUDGET_S=${BUDGET_S:-14400}
NOISE=$HOME/build-scratch/laptop_noise.jsonl
export PATH="$HOME/.local/bin:$PATH"
[ "$DRY" = 1 ] && export NIGHT_DRY=1
export NIGHT_DEADLINE=$(($(date +%s) + 3600)) # the smoke run's; OUT=main* sets its own from the budget
# shellcheck disable=SC1091
. "$R/laptop-night-queue-20261022/night_lib.sh"

expand() { local part a b; for part in ${1//,/ }; do a=${part%-*}; b=${part#*-}; seq "$a" "$b"; done | tr '\n' ' '; }
allowed="$(sed -n 's/^Cpus_allowed_list:[[:space:]]*//p' /proc/self/status)"
lane="${HUMEM_HOST_LANE:-}"
cpus="${HUMEM_HOST_CPUS:-}"
if [ "$DRY" = 1 ]; then
    CORES=${RWM_DRY_CORES:-14-15}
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

refuse() { echo "$*" | tee "$O/REFUSED.txt" >&2; exit 2; }
(cd "$R" && sha256sum --quiet -c "$H/SHA256SUMS") || refuse "a file of the kit differs from SHA256SUMS"
[ -s "$H/arms.lock" ] || refuse "no arms.lock: run build_arms.sh first"
img="$(docker image inspect eclipse-temurin:25-jdk --format '{{.Id}}' 2>/dev/null)"
[ "$img" = "$(cat "$H/image25.lock")" ] || refuse "eclipse-temurin:25-jdk is not the pinned image of image25.lock"
declare -A LIB
ARMS=()
while IFS=$'\t' read -r label _pos full lib _src _subject; do
    case $label in ''|'#'*) continue;; esac
    want=$(awk -F'\t' -v l="$label" -v c="$full" '$1 == l && $2 == c {print $3}' "$H/arms.lock")
    [ -n "$want" ] || continue
    L=${lib//\$HOME/$HOME}
    E=$(ls "$L"/arcadedb-engine-*.jar 2>/dev/null | grep -vE 'sources|tests' | head -1)
    [ -n "$E" ] && [ "$(sha256sum "$E" | cut -c1-64)" = "$want" ] || refuse "engine jar of arm $label is missing or differs from arms.lock"
    LIB[$label]=$L; ARMS+=("$label")
done < "$H/arms.tsv"
[ -n "${LIB[p0000]:-}" ] && [ -n "${LIB[p0000z]:-}" ] && [ -n "${LIB[p1056]:-}" ] || refuse "the arms p0000, p0000z, and p1056 are required"
SUMS="$(cat "$H/SHA256SUMS" "$H/arms.lock" | sha256sum | cut -c1-64)"
if [ "$OUT" != smoke ] && [ "$DRY" != 1 ]; then
    [ "$(cat "$H/smoke/PASS" 2>/dev/null)" = "pass $SUMS" ] || refuse "no smoke/PASS for this kit: queue OUT=smoke first"
fi
rm -f "$O/REFUSED.txt"

{
    printf 'started %s\nhost %s\nkernel %s\nout %s\ndry %s\ncores %s\narms %s\n' "$(date -Is)" "$(hostname)" "$(uname -srm)" "$OUT" "$DRY" "$CORES" "${ARMS[*]}"
    printf 'nproc %s\nCpus_allowed_list %s\n' "$(nproc)" "$allowed"
    printf 'HUMEM_HOST_LANE=%s HUMEM_HOST_CPUS=%s HUMEM_HOST_LANE_CLASS=%s HUMEM_HOST_MEMORY_GB=%s budget_s=%s\n' \
        "$lane" "$cpus" "${HUMEM_HOST_LANE_CLASS:-}" "${HUMEM_HOST_MEMORY_GB:-}" "$BUDGET_S"
    printf 'governor %s\nno_turbo %s\npkg_c %s\nimage25 %s\n' "$(cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor 2>/dev/null || echo unknown)" \
        "$(cat /sys/devices/system/cpu/intel_pstate/no_turbo 2>/dev/null || echo unknown)" "$(pkg_temp)" "$img"
    printf 'power_online %s\n' "$(cat /sys/class/power_supply/A*/online 2>/dev/null | tr '\n' ' ')"
    grep -m1 'model name' /proc/cpuinfo
    printf 'kit and arms sum %s\n' "$SUMS"
    throttle start
} >>"$O/env.txt"

finish() { throttle end >>"$O/env.txt"; lanes_check end >"$O/lanes-end.txt" 2>&1 || true; printf 'finished %s rc %s pkg_c %s\n' "$(date -Is)" "$1" "$(pkg_temp)" >>"$O/env.txt"; exit "$1"; }
py() { uv run --no-project --python 3.12 python -I -B "$@"; }

# one run: DIR ARM ROUND ARGS; 0 = done or already done, 1 = failed (crash, timeout, a MATCH figure missing, gate gave up)
one() {
    local d=$1 a=$2 k=$3 args=$4 f=$1/$2.$3 t0 p0 m0
    [ -s "$f.txt" ] && [ -s "$f.meta" ] && return 0
    night_gate || return 1
    t0=$(date +%s.%N); p0=$(pkg_temp); m0=$(thr)
    # shellcheck disable=SC2086
    (export CORES NICE=0 XMX=2g MEM=3g TMO=900 GATE_WAIT=1800
        bash "$H/run1.sh" "$H/TraverseCost.java" "${LIB[$a]}" 25 "$f" $args >/dev/null 2>&1)
    if ! grep -q '^# exit 0' "$f.txt" 2>/dev/null || [ "$(grep -c '^RESULT SQL MATCH' "$f.txt")" != 3 ]; then
        [ -e "$f.txt" ] && mv "$f.txt" "$d/$a.$k.failed.$(date +%s)"
        echo "$(date +%T) $(basename "$d") $a round $k FAILED (see $f.raw)"
        return 1
    fi
    echo "{\"t0\": $t0, \"t1\": $(date +%s.%N), \"pkg_c\": $( [ "$p0" = NA ] && echo null || echo "$p0"), \"throttle_ms\": $(( $(thr) - m0 )), \"ncores\": 2}" >"$f.meta"
    echo "$(date +%T) $(basename "$d") $a round $k done"
}
try3() { # try3 DIR ARM ROUND ARGS: three tries, then the study stops
    local tries=0
    until one "$@"; do
        tries=$((tries + 1))
        [ "$tries" -ge 3 ] && { echo "$(date +%T) $(basename "$1") $2 round $3 failed 3 times: stop"; finish 1; }
        [ "$DRY" = 1 ] || sleep 60
    done
}
score() { py "$H/score.py" "$1" "$2" "$3" "$NOISE" 2>>"$O/score.err"; }

if [ "$OUT" = smoke ]; then
    rm -f "$O/PASS"
    ARGS="20000 5 20"
    L=$O/load; mkdir -p "$L"
    ref=""; bad=0
    for a in "${ARMS[@]}"; do
        try3 "$L" "$a" 0 "$ARGS"
        # the answer-bearing part of every SQL RESULT line must equal that of 8964e4f3ce (p0000, the first arm)
        ans=$(grep '^RESULT SQL ' "$L/$a.0.txt" | sed -E 's/ p50 +[0-9.]+ ms/ /; s/ \([0-9.]+ us per vertex.*//' | tr -s ' ')
        [ -n "$ref" ] || ref=$ans
        [ "$ans" = "$ref" ] || { echo "answers of $a differ from p0000:"; printf '%s\n' "$ans"; bad=1; }
    done
    [ "$bad" = 0 ] || finish 1
    P=$O/aa; mkdir -p "$P"
    for k in 0 1 2 3 4 5 6 7 8; do
        if [ $((k % 2)) = 0 ]; then set -- p0000 p0000z; else set -- p0000z p0000; fi
        for a in "$@"; do try3 "$P" "$a" "$k" "$ARGS"; done
    done
    n=$(score "$P" p0000 p0000z) || { echo "scoring failed, see $O/score.err"; finish 1; }
    touch "$P/done"
    next=$(py "$H/plan.py" "$H" "$O") || { echo "plan.py failed"; finish 1; }
    echo "pipeline: $n clean pairs in the small A/A pair; plan.py answered: $next"
    if [ "$DRY" = 1 ]; then echo "dry $SUMS" >"$O/PASS"; else echo "pass $SUMS" >"$O/PASS"; fi
    echo "SMOKE PASS (${#ARMS[@]} arms)"
    finish 0
fi

USED_F=$O/budget.used
used0=$(cat "$USED_F" 2>/dev/null || echo 0)
T0=$(date +%s)
DEADLINE=$((T0 + BUDGET_S - used0))
export NIGHT_DEADLINE=$DEADLINE
spend() { echo $((used0 + $(date +%s) - T0)) >"$USED_F"; }
left() { echo $((DEADLINE - $(date +%s))); }
final() { echo "$(date +%T) $1"; py "$H/plan.py" "$H" "$O" --final "$1" || finish 1; spend; finish 0; }

while :; do
    next=$(py "$H/plan.py" "$H" "$O") || { echo "plan.py failed"; finish 1; }
    [ "$next" = DONE ] && break
    read -r verb STAGE REF TEST <<<"$next"
    [ "$verb" = RUN ] && [ -n "${LIB[$REF]:-}" ] && [ -n "${LIB[$TEST]:-}" ] || { echo "plan.py answered '$next'"; finish 1; }
    S=$O/$STAGE; mkdir -p "$S"
    # a stage that already has runs is finished off, whatever the budget left
    [ -n "$(ls "$S" 2>/dev/null)" ] || [ "$(left)" -ge 720 ] || final "budget of $BUDGET_S s: under 720 s left"
    echo "$(date +%T) == $STAGE: $REF against $TEST, $(left) s of budget left"
    k=0; n=0
    while [ "$k" -le 22 ]; do
        [ "$(left)" -le 0 ] && { echo "$(date +%T) budget spent inside $STAGE after round $((k - 1))"; break; }
        if [ $((k % 2)) = 0 ]; then set -- "$REF" "$TEST"; else set -- "$TEST" "$REF"; fi
        for a in "$@"; do try3 "$S" "$a" "$k" "200000 5 100"; done
        spend
        # score after round 12, then after every second round
        if [ "$k" -ge 12 ] && [ $((k % 2)) = 0 ]; then
            n=$(score "$S" "$REF" "$TEST") || { echo "scoring failed, see $O/score.err"; finish 1; }
            echo "$(date +%T) $STAGE: $n clean pairs after round $k"
            [ "$n" -ge 10 ] && break
        fi
        k=$((k + 1))
    done
    if ls "$S"/*.meta >/dev/null 2>&1; then
        score "$S" "$REF" "$TEST" >/dev/null || { echo "scoring failed, see $O/score.err"; finish 1; }
        touch "$S/done"
    else
        final "budget of $BUDGET_S s spent before a run of $STAGE"
    fi
    [ "$(left)" -gt 0 ] || final "budget of $BUDGET_S s spent"
done
spend
grep -m1 '^State:' "$O/SUMMARY.md"
echo "ALLDONE $O"
finish 0
