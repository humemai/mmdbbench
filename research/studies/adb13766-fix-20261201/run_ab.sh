#!/usr/bin/env bash
# adb13766-fix: the timed A/B of the fix for ArcadeData/arcadedb#13766 (SQL MATCH while:/maxDepth: slower since #11503).
# A = upstream main at the branch point, B = the fix branch head, Z = A again (the A/A arm); engine jars and libraries from
# build.sh (config.env). Program: the sweep's traverse-cost/TraverseCost.java (200000 vertices, out-degree 5, 100 starts): the
# three SQL MATCH figures are the claim, API BFS, SQL TRAVERSE (both orders) and Cypher [*1..4] are the controls.
# Protocol of regression-sweep-1527488fb5-laptop-20261201-full: one fresh JVM per arm and round through run1.sh (docker
# eclipse-temurin:<jdk>-jdk, -Xmx2g, compact headers on 25, 3 GB container, nice 0 on the lane's cpus), rounds 0..12 and then
# +2 up to 22 until every figure has 10 clean pairs in both B/A and Z/A; round 0 is dropped by ab.py; the three arms run in
# the 6 orders in turn (abz bza zab azb zba baz), so each pair runs in both orders equally often. Scoring: tools/ab.py (copy) per
# figure, ratio = median of per-round ratios with a bootstrap 95% interval, --noise with the laptop noise log; summarize.py
# writes analysis.txt. JDK 25, then JDK 21.
# The laptop's Worker starts this in the study folder as `bash ./run_ab.sh` with OUT=<label> (main or smoke); output goes to night.log.
# Lane: compare1 (6,7) with no cell class. One timed study at a time: the run takes ~/build-scratch/laptop-timed.lock exclusively
# (agents' heavy builds take it shared), then refuses unless the laptop Worker reports every other lane idle and no other job
# running (lanes_idle.py; lanes-start.txt). Throttle counters of the lane's cpus go to env.txt at the start and the end, and each
# run's throttle_ms and package temperature to its .meta. A restarted job keeps the finished (arm, round) files.
# Exit: 0 analysis.txt is written (its outcome line says what it found), 1 a round failed 3 times, 2 usage, a sum, a pin or an
# input is wrong, 4 three runs in a row without a figure line, 5 not confined to a lane of 2 cpus, 6 another timed study or job
# runs (or the lane state cannot be read).
# K_DRYRUN=1 skips the lane confinement, the lane check's refusal and the timed lock, runs on CORES (default 14-15) at nice 19,
# 2 rounds of a small graph into $K_OUT_ROOT/$OUT: it tests the kit and measures nothing; the lane check still runs and its answer
# is recorded.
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
smoke) ROUNDS0=1 MAXR=1 WANT=1 JDKS="25" ;;
main) ROUNDS0=$K_ROUNDS0 MAXR=$K_MAXR WANT=$K_WANT JDKS=$K_JDKS ;;
*)
    echo "OUT must be smoke or main (got '$OUT')" >&2
    exit 2
    ;;
esac
ARGS=$K_ARGS NICE=0
DRY="${K_DRYRUN:-0}"
O="$HERE/$OUT"
if [ "$DRY" = 1 ]; then
    O="${K_OUT_ROOT:?a dry run needs K_OUT_ROOT}/$OUT"
    ROUNDS0=1 MAXR=1 WANT=1 ARGS="20000 5 20" NICE=19
fi
mkdir -p "$O"

(cd "$HERE" && sha256sum --quiet -c SHA256SUMS) || {
    echo "the kit differs from SHA256SUMS: a partial copy or an edit" >&2
    exit 2
}

expand() { local part a b; for part in ${1//,/ }; do a=${part%-*}; b=${part#*-}; seq "$a" "$b"; done | tr '\n' ' '; }
allowed="$(sed -n 's/^Cpus_allowed_list:[[:space:]]*//p' /proc/self/status)"
lane="${HUMEM_HOST_LANE:-}"
cpus="${HUMEM_HOST_CPUS:-}"
if [ "$DRY" != 1 ]; then
    if [ -z "$cpus" ] || [ "$(expand "$allowed")" != "$(expand "$cpus")" ] || [ "$(nproc)" != 2 ]; then
        printf 'refused: Cpus_allowed_list=%s HUMEM_HOST_CPUS=%s HUMEM_HOST_LANE=%s nproc=%s; %s needs a lane of 2 cpus\n' \
            "$allowed" "$cpus" "$lane" "$(nproc)" "$OUT" | tee "$O/REFUSED.txt" >&2
        exit 5
    fi
    CORES=$(expand "$cpus" | sed 's/ $//; s/ /,/g')
else
    CORES=${CORES:-14-15}
fi
export CORES

# --- one timed study at a time (the block of night3-tv298w-java-20261201) ---
throttle() {
    local c d
    for c in $(expand "${cpus:-$CORES}"); do
        d=/sys/devices/system/cpu/cpu$c/thermal_throttle
        printf 'throttle %s cpu%s core %s package %s core_ms %s package_ms %s\n' "$1" "$c" \
            "$(cat "$d/core_throttle_count" 2>/dev/null || echo unknown)" "$(cat "$d/package_throttle_count" 2>/dev/null || echo unknown)" \
            "$(cat "$d/core_throttle_total_time_ms" 2>/dev/null || echo unknown)" "$(cat "$d/package_throttle_total_time_ms" 2>/dev/null || echo unknown)"
    done
}
lanes_check() {
    local units
    units="$(systemctl --user list-units --state=active --no-legend --plain 'humem-job-*' 2>/dev/null | awk '{print $1}' | tr '\n' ' ')"
    printf 'lane check %s at %s, lane %s, unit %s\n' "$1" "$(date -u +%FT%TZ)" "${lane:-none}" "${HUMEMOPS_JOB:-none}"
    # shellcheck disable=SC2086
    (cd "$HOME/.local/share/controlplane/app/current" && UV_NO_SYNC=1 UV_NO_DEV=1 uv run controlplane worker status --json) |
        uv run --no-project python -I "$HERE/lanes_idle.py" "$lane" "${HUMEMOPS_JOB:-}" $units
}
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
# --- end of the block ---

# the inputs: both engine jars and the two JDK images
ea="$(ls "$K_LIB_A"/arcadedb-engine-*.jar | grep -vE 'sources|tests' | head -1)"
eb="$(ls "$K_LIB_B"/arcadedb-engine-*.jar | grep -vE 'sources|tests' | head -1)"
[ "$(sha256sum <"$ea" | cut -c1-64)" = "$K_ENGINE_A_SHA256" ] || { echo "$ea is missing or is not the pinned A build" >&2; exit 2; }
[ "$(sha256sum <"$eb" | cut -c1-64)" = "$K_ENGINE_B_SHA256" ] || { echo "$eb is missing or is not the pinned B build" >&2; exit 2; }
for jdk in $JDKS; do
    want=K_IMG$jdk
    [ "$(docker image inspect "eclipse-temurin:$jdk-jdk" --format '{{.Id}}' 2>/dev/null)" = "${!want}" ] ||
        { echo "eclipse-temurin:$jdk-jdk is not the pinned image ${!want}" >&2; exit 2; }
done

pkg_temp() { local z; for z in /sys/class/thermal/thermal_zone*; do [ "$(cat "$z/type")" = x86_pkg_temp ] && { echo $(($(cat "$z/temp") / 1000)); return; }; done; echo 0; }
thr() { local c s=0; for c in $(expand "$CORES"); do s=$((s + $(cat "/sys/devices/system/cpu/cpu$c/thermal_throttle/core_throttle_total_time_ms" 2>/dev/null || echo 0))); done; echo $s; }

{
    printf 'started %s\nhost %s\nkernel %s\nlabel %s\ndry %s\n' "$(date -Is)" "$(hostname)" "$(uname -srm)" "$OUT" "$DRY"
    printf 'nproc %s\nCpus_allowed_list %s\ncontainers on cpus %s nice %s\n' "$(nproc)" "$allowed" "$CORES" "$NICE"
    printf 'HUMEM_HOST_LANE=%s HUMEM_HOST_CPUS=%s HUMEM_HOST_LANE_CLASS=%s HUMEM_HOST_CELL_CLASS=%s HUMEM_HOST_MEMORY_GB=%s NIGHT_DEADLINE=%s\n' \
        "$lane" "$cpus" "${HUMEM_HOST_LANE_CLASS:-}" "${HUMEM_HOST_CELL_CLASS:-}" "${HUMEM_HOST_MEMORY_GB:-}" "${NIGHT_DEADLINE:-}"
    printf 'A %s lib %s engine sha256 %s\nB %s lib %s engine sha256 %s\nZ = A\n' "$K_A_FULL" "$K_LIB_A" "$K_ENGINE_A_SHA256" "$K_B_FULL" "$K_LIB_B" "$K_ENGINE_B_SHA256"
    printf 'program TraverseCost.java %s; -Xmx%s, container %s, timeout %s s; jdks %s; rounds 0..%s, then +2 up to %s until %s clean pairs\n' \
        "$ARGS" "$K_XMX" "$K_MEM" "$K_TMO" "$JDKS" "$ROUNDS0" "$MAXR" "$WANT"
    printf 'governor %s\nno_turbo %s\npkg_c %s\n' "$(cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor 2>/dev/null || echo unknown)" \
        "$(cat /sys/devices/system/cpu/intel_pstate/no_turbo 2>/dev/null || echo unknown)" "$(pkg_temp)"
    printf 'power_online %s\n' "$(cat /sys/class/power_supply/A*/online 2>/dev/null | tr '\n' ' ')"
    grep -m1 'model name' /proc/cpuinfo
    printf 'kit sums:\n'
    cat "$HERE/SHA256SUMS"
    throttle start
} >>"$O/env.txt"

PERMS=(abz bza zab azb zba baz)
EMPTY=0
failed=0
# one ARM K: skipped when finished; 1 = redo the round (memory gate SKIPPED, crash, timeout); an exit-0 run without a figure line
# counts toward the empty-run guard (3 in a row: exit 4)
one() {
    local arm=$1 k=$2 lib f=$D/$1.$2 t0 p0 m0
    [ -s "$f.txt" ] && [ -s "$f.meta" ] && return 0
    if [ "$arm" = b ]; then lib=$K_LIB_B; else lib=$K_LIB_A; fi
    t0=$(date +%s.%N) p0=$(pkg_temp) m0=$(thr)
    # shellcheck disable=SC2086
    (export CORES NICE XMX=$K_XMX MEM=$K_MEM TMO=$K_TMO GATE_WAIT=1800
        bash "$HERE/run1.sh" "$HERE/TraverseCost.java" "$lib" "$JDK" "$f" $ARGS >/dev/null 2>&1) || true
    echo "{\"t0\": $t0, \"t1\": $(date +%s.%N), \"pkg_c\": $p0, \"throttle_ms\": $(($(thr) - m0)), \"ncores\": 2}" >"$f.meta"
    if ! grep -q '^# exit 0' "$f.txt" 2>/dev/null; then
        rm -f "$f".txt "$f".meta "$f".raw "$f".stderr
        return 1
    fi
    if ! grep -q '^RESULT SQL MATCH' "$f.txt"; then
        EMPTY=$((EMPTY + 1))
        rm -f "$f".meta
        mv "$f.txt" "$f.empty.$EMPTY"
        [ "$EMPTY" -ge 3 ] && { echo "$(date -Is) jdk$JDK: 3 runs in a row without a figure line: stop (empty-run guard)" | tee -a "$O/log.txt"; exit 4; }
        return 1
    fi
    EMPTY=0
    echo "$(date -Is) jdk$JDK $arm round $k done" >>"$O/log.txt"
}
round() {
    local k=$1 tries=0 order arm ok
    order=${PERMS[$((k % 6))]}
    while :; do
        ok=1
        for arm in $(echo "$order" | fold -w1); do one "$arm" "$k" || { ok=0; break; }; done
        [ "$ok" = 1 ] && return 0
        rm -f "$D"/[abz].$k.*
        tries=$((tries + 1))
        echo "$(date -Is) jdk$JDK round $k failed (try $tries)" | tee -a "$O/log.txt" >&2
        [ "$tries" -ge 3 ] && { failed=1; return 1; }
        sleep 60
    done
}
# the two views B/A and Z/A as the sweep's old/new directories, then ab_jsonl.py and ab.py per figure (the p50 of each RESULT line)
analyse() {
    local v src i key k f ext
    for v in ba za; do
        src=${v:0:1}
        rm -rf "${D:?}/$v"
        mkdir -p "$D/$v"
        for f in "$D"/a.*.txt; do
            [ -e "$f" ] || continue
            k=$(basename "$f" .txt)
            k=${k#a.}
            [ -s "$D/$src.$k.txt" ] && [ -s "$D/a.$k.meta" ] && [ -s "$D/$src.$k.meta" ] || continue
            for ext in txt meta raw; do
                if [ -e "$D/a.$k.$ext" ]; then ln -s "../a.$k.$ext" "$D/$v/old.$k.$ext"; fi
                if [ -e "$D/$src.$k.$ext" ]; then ln -s "../$src.$k.$ext" "$D/$v/new.$k.$ext"; fi
            done
        done
        (cd "$D/$v" && env -u AB_COLS uv run --no-project --python 3.12 python -I -B "$HERE/ab_jsonl.py" "$D/$v" >/dev/null 2>&1) || true
        : >"$D/$v/ab-verdicts.log"
        [ -s "$D/$v/jsonl/keys.txt" ] || continue
        while IFS=$'\t' read -r i key; do
            case "$key" in "('RESULT "*"', 0, 'ms')") ;; *) continue ;; esac
            case "$key" in *"RESULT engine"*|*"traverse loop"*) continue ;; esac
            echo "== $key" >>"$D/$v/ab-verdicts.log"
            uv run --no-project --python 3.12 python -I -B "$HERE/ab.py" "$D/$v/jsonl/$i.jsonl" --noise "$HOME/build-scratch/laptop_noise.jsonl" >>"$D/$v/ab-verdicts.log" 2>&1 || true
        done <"$D/$v/jsonl/keys.txt"
    done
}
minclean() {
    local a b
    a=$(uv run --no-project --python 3.12 python -I -B "$HERE/score.py" minclean "$D/ba/ab-verdicts.log")
    b=$(uv run --no-project --python 3.12 python -I -B "$HERE/score.py" minclean "$D/za/ab-verdicts.log")
    [ "$a" -lt "$b" ] && echo "$a" || echo "$b"
}
late() { [ -n "${NIGHT_DEADLINE:-}" ] && [ "$(date +%s)" -gt $((NIGHT_DEADLINE - 600)) ]; }

for JDK in $JDKS; do
    D=$O/traversecost-jdk$JDK
    mkdir -p "$D"
    echo "$(date -Is) == jdk$JDK: rounds 0..$ROUNDS0, then +2 up to $MAXR until $WANT clean pairs" >>"$O/log.txt"
    stop=0
    for k in $(seq 0 "$ROUNDS0"); do
        late && { echo "$(date -Is) within 10 minutes of the deadline: no new round" | tee -a "$O/log.txt"; stop=1; break; }
        round "$k" || { stop=1; break; }
    done
    analyse
    k=$ROUNDS0
    while [ "$stop" = 0 ] && [ "$k" -lt "$MAXR" ] && [ "$(minclean)" -lt "$WANT" ]; do
        late && { echo "$(date -Is) within 10 minutes of the deadline: no new round" | tee -a "$O/log.txt"; break; }
        round $((k + 1)) || break
        [ $((k + 2)) -le "$MAXR" ] && { round $((k + 2)) || break; }
        k=$((k + 2))
        analyse
    done
    analyse
    [ "$failed" = 0 ] || break
done

uv run --no-project --python 3.12 python -I -B "$HERE/summarize.py" "$O" "$WANT" >"$O/analysis.txt.part" && mv "$O/analysis.txt.part" "$O/analysis.txt"
throttle end >>"$O/env.txt"
lanes_check end >"$O/lanes-end.txt" 2>&1 || true
printf 'finished %s failed %s pkg_c %s\n' "$(date -Is)" "$failed" "$(pkg_temp)" >>"$O/env.txt"
grep -m1 '^outcome' "$O/analysis.txt" || true
[ "$failed" = 0 ] || exit 1
exit 0
