#!/usr/bin/env bash
# mini_run.sh PR (2026-11-15; REMOVE WHEN: the post4-glue-ab-mini study is finished). ON THE MINI: the timed per-candidate run of the post4 A/B (GLUE_CAND=PR, OUT=cand-PR in the study folder, run_ab.sh UNCHANGED as registered for the laptop) as a SOLO job on two P threads, with the lane kit's guard. Modelled on the spread study's mini_run.sh.
# MINI_UNTIL='YYYY-MM-DD HH:MM' is mandatory (the dead-man deadline, at most 14 h ahead): no unit round starts after it; mini_watch.py kills the run at until + 45 min. Exit codes are run_ab.sh's: 0 ALLDONE, 75 paused (resume: run this again, finished runs are skipped), 1 refused or failed; 4 = a check here refused.
# Refuses (exit 4, a STUDY RUN line in ~/STATUS.txt) unless: no overriding variable is set, MINI_UNTIL is valid, no kill-switch file, turbo is off, governor and EPP are the expected ones, the two threads are P threads of two different cores,
# the guard prints 'guard: clean', the dry run passed for these very scripts, MemAvailable >= cap + 8 GiB, disk >= 10 GiB, the noise sampler is fresh, every sha256 list matches, and the solo lease is granted (ADMIT OK).
# Kill: touch ~/studies/post4-glue-ab-20261115/STOP (or ~/ab-lanes/STOP, or <OUT>/STOP); the watcher kills the run within 5 s; the study resumes later.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/mini_env.sh" || exit 1
STATUS=${MINI_STATUS:-$HOME/STATUS.txt}
say() { echo "[$(date -Is)] STUDY RUN $*" >> "$STATUS"; }
die() { echo "mini_run.sh: REFUSED: $*" >&2; say "REFUSED: $*"; exit "${2:-4}"; }
CAND=${1:-}; case $CAND in 389|390|391|392|393|394|395|396|397|398|[0-9][0-9][0-9]fix|integration-v[0-9]*) ;; *) echo "usage: MINI_UNTIL='YYYY-MM-DD HH:MM' mini_run.sh PR (389..398) | NNNfix | integration-vN | integration-vN-pub" >&2; exit 2;; esac
[ -f "$STUDY/cand/$CAND.env" ] || { echo "mini_run.sh: no $STUDY/cand/$CAND.env" >&2; exit 4; }
export GLUE_CAND=$CAND
for v in NIGHT_DRY GLUE_SMOKE_NOCAND GLUE_UNITS GLUE_AA GLUE_B_IS_A GLUE_CANARY_ONLY SCORE_NOISE NROUNDS MAXR OUT CPUS GLUE_BASE_OVERRIDE GLUE_A_NATIVE; do [ -z "${!v:-}" ] || die "$v is set in the environment ($v=${!v}): the rules are fixed (README sections 3 and 4), a variant is a new study"; done
[ "${GLUE_SCALE:-full}" = full ] || die "GLUE_SCALE=${GLUE_SCALE} is for the untimed dry run only"
case $CAND in 391|392|396) export MAXR=40;; esac   # README amendment 5: the JVM candidates whose laptop runs ended all-WEAK at the cap 20 get the cap 40 (the rule is otherwise the registered one)
case $CAND in integration-v*-pub) export GLUE_A_NATIVE=published;; esac   # README amendment 6: the extra published-native study (native units only, A = the PyPI post3 wheel, the kit's own switch); the gate itself keeps the CI-built post3 native as A
[ -n "${MINI_UNTIL:-}" ] || die "MINI_UNTIL='YYYY-MM-DD HH:MM' is mandatory (the dead-man deadline)"
UNTIL_E=$(date -d "$MINI_UNTIL" +%s 2> /dev/null) || die "cannot read MINI_UNTIL '$MINI_UNTIL'"
NOW=$(date +%s)
[ "$UNTIL_E" -gt "$NOW" ] || die "MINI_UNTIL '$MINI_UNTIL' is in the past"
[ $((UNTIL_E - NOW)) -le $((MINI_MAX_HOURS * 3600)) ] || die "MINI_UNTIL is more than $MINI_MAX_HOURS h away (the dead-man deadline is a safety)"
OUTD=$STUDY/cand-$CAND; MINI_OUT=cand-$CAND
for f in "$MINI_ROOT/STOP" "$LANE_ROOT/STOP" "$OUTD/STOP"; do [ ! -e "$f" ] || die "kill switch $f exists"; done
[ "$(cat /sys/devices/system/cpu/intel_pstate/no_turbo 2> /dev/null)" = 1 ] || die "intel_pstate/no_turbo is not 1: turbo is on, no timed study starts (numbers from turbo-on and turbo-off runs are not comparable)"
read -r C1 C2 <<< "${MINI_CPUS//,/ }"
[ -n "${C1:-}" ] && [ -n "${C2:-}" ] && [ "$C1" != "$C2" ] || die "MINI_CPUS must name two different threads, got '$MINI_CPUS'"
PR=$(cat /sys/devices/cpu_core/cpus 2> /dev/null); case $PR in *-*) PLO=${PR%-*}; PHI=${PR#*-};; *) die "cannot read the P-thread range ($PR)";; esac
for c in "$C1" "$C2"; do
  [ "$c" -ge "$PLO" ] && [ "$c" -le "$PHI" ] || die "cpu $c is not a P thread ($PR): a timed job gets a homogeneous cpuset"
  [ "$(cat /sys/devices/system/cpu/cpu$c/cpufreq/scaling_governor)" = "$MINI_EXPECT_GOV" ] || die "cpu $c governor is $(cat /sys/devices/system/cpu/cpu$c/cpufreq/scaling_governor), expected $MINI_EXPECT_GOV (MINI_EXPECT_GOV overrides, recorded)"
  [ "$(cat /sys/devices/system/cpu/cpu$c/cpufreq/energy_performance_preference)" = "$MINI_EXPECT_EPP" ] || die "cpu $c EPP is not $MINI_EXPECT_EPP"
done
sib=$(cat /sys/devices/system/cpu/cpu$C1/topology/thread_siblings_list); case ",${sib/-/,}," in *",$C2,"*) die "cpus $C1 and $C2 are SMT siblings of one core: use two different cores";; esac
g=$(python3 -I "$MINI_KIT/lanes.py" guard 2>&1); grc=$?
if [ "$grc" != 0 ] || ! printf '%s\n' "$g" | grep -qx 'guard: clean'; then printf '%s\n' "$g" >&2; die "the guard does not print 'guard: clean' (rc $grc): something else is alive on the mini"; fi
( cd "$STUDY" && sha256sum -c --quiet SHA256SUMS ) || die "a study file differs from SHA256SUMS"
( cd "$MINI_DIR" && sha256sum -c --quiet SHA256SUMS.mini ) || die "a mini script differs from SHA256SUMS.mini"
( cd "$MINI_ROOT" && sha256sum -c --quiet DEPLOY.sha256 ) || die "a deployed file differs from DEPLOY.sha256 (wheels, tools, kit, night_lib)"
SUMS=$(sha256sum "$MINI_DIR/SHA256SUMS.mini" | cut -d' ' -f1)
BACKS=$( H_ENV=$STUDY; UNITS_ALL=; . "$STUDY/cand/$CAND.env"; echo $BACKENDS )   # H_ENV and UNITS_ALL: the integration selectors source a .pair file and UNITS_ALL of env.sh
for be in $BACKS; do grep -q " sums=$SUMS\$" "$MINI_ROOT/dry/$MINI_DRY_MARK-$be" 2> /dev/null || die "no valid dry-run marker ($MINI_DRY_MARK-$be) for these scripts: run mini_dry.sh first (a changed mini script invalidates it)"; done
AV=$(awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo)
[ "$AV" -ge $((MINI_CAP_GB + MINI_HEADROOM_GB)) ] || die "MemAvailable ${AV} GiB < $((MINI_CAP_GB + MINI_HEADROOM_GB)) GiB (cap $MINI_CAP_GB + headroom $MINI_HEADROOM_GB)"
DF=$(df --output=avail -BG "$MINI_ROOT" | tail -n 1 | tr -dc 0-9); [ "$DF" -ge 10 ] || die "disk free ${DF} GiB < 10 at $MINI_ROOT"
[ -f "$MINI_NOISE_SRC" ] && [ $(( $(date +%s) - $(stat -c %Y "$MINI_NOISE_SRC") )) -le 60 ] || die "the noise sampler's file $MINI_NOISE_SRC is missing or older than 60 s (mini_noise.py not running): ab.py would drop every round"
ADM=$(python3 -I "$MINI_KIT/lanes.py" solo-admit --job "$MINI_JOB" --pid $$ --ttl $((UNTIL_E + 3600 - NOW))) || die "solo lease refused: $ADM"
echo "$ADM"
RUNPID=; WPID=; SID=
kill_session_sh() { local sid=$1 sig=$2 p st rest; for p in /proc/[0-9]*; do st=$(cat "$p/stat" 2> /dev/null) || continue; rest=${st##*) }; set -- $rest; [ "${4:-}" = "$sid" ] && kill -"$sig" "${p#/proc/}" 2> /dev/null; done; return 0; }
cleanup() { [ -n "$WPID" ] && kill "$WPID" 2> /dev/null; python3 -I "$MINI_KIT/lanes.py" solo-release --job "$MINI_JOB" > /dev/null 2>&1; }
trap cleanup EXIT
trap 'say "signal: stopping the run (session $SID)"; [ -n "$SID" ] && { kill_session_sh "$SID" TERM; sleep 20; kill_session_sh "$SID" KILL; }; exit 130' INT TERM
mkdir -p "$OUTD/mini" "$MINI_ROOT/dry"; [ -s "$OUTD/mini/STOPPED" ] && mv "$OUTD/mini/STOPPED" "$OUTD/mini/STOPPED.$(date +%Y%m%d%H%M%S)"
SCOPE=(); SCOPE_NOTE="NO scope (systemd-run --user --scope failed): the ${MINI_CAP_GB}G cap is NOT enforced"
if systemd-run --user --scope --quiet --collect -p MemoryMax=64M -p MemorySwapMax=0 -- true 2> /dev/null; then SCOPE=(systemd-run --user --scope --quiet --collect -p "MemoryMax=${MINI_CAP_GB}G" -p MemorySwapMax=0 --); SCOPE_NOTE="systemd scope MemoryMax=${MINI_CAP_GB}G MemorySwapMax=0 (the cell: docker --memory 16g --memory-swap 16g)"; fi
readback() { # readback FILE LABEL: the turbo, governor and frequency read-back and the host state
  { echo "== $2 $(date -Is)"; echo "no_turbo=$(cat /sys/devices/system/cpu/intel_pstate/no_turbo)"
    local c; for c in $C1 $C2; do echo "cpu$c gov=$(cat /sys/devices/system/cpu/cpu$c/cpufreq/scaling_governor) epp=$(cat /sys/devices/system/cpu/cpu$c/cpufreq/energy_performance_preference) cur_khz=$(cat /sys/devices/system/cpu/cpu$c/cpufreq/scaling_cur_freq) max_khz=$(cat /sys/devices/system/cpu/cpu$c/cpufreq/scaling_max_freq) throttle_ms=$(cat /sys/devices/system/cpu/cpu$c/thermal_throttle/core_throttle_total_time_ms)"; done
    echo "pkg_c=$(night_pkg_c)"; echo "package_throttle_ms=$(cat /sys/devices/system/cpu/cpu$C1/thermal_throttle/package_throttle_total_time_ms)"; echo "MemAvailable_GiB=$(awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo)"
    echo "cpuidle_exit_latency_us=$(cat /sys/devices/system/cpu/cpu$C1/cpuidle/state*/latency 2> /dev/null | tr '\n' ' ')"; } >> "$1"
}
night_pkg_c() { local h; for h in /sys/class/hwmon/hwmon*; do [ "$(cat "$h/name" 2> /dev/null)" = coretemp ] && { echo $(( $(cat "$h/temp1_input") / 1000 )); return; }; done; echo na; }
{ echo "mini_run.sh start $(date -Is); until $MINI_UNTIL"; echo "candidate PR #$CAND (backends $BACKS), OUT=$MINI_OUT; heap native $GLUE_ISOLATE_ARGS, jvm $GLUE_JVM_ARGS"; echo "host $(hostname); kernel $(uname -r); $(grep -m1 'model name' /proc/cpuinfo)"; echo "threads $MINI_CPUS (siblings $(cat /sys/devices/system/cpu/cpu$C1/topology/thread_siblings_list) and $(cat /sys/devices/system/cpu/cpu$C2/topology/thread_siblings_list) idle), harness $MINI_HARNESS_CPUS, cpu_dma_latency target ${MINI_DMA_US} us"
  echo "scope: $SCOPE_NOTE"; echo "uv $(uv --version); python $(UV_OFFLINE=1 uv run --no-project --offline python -I -c 'import sys; print(sys.version.split()[0])' 2> /dev/null)"; echo "fs: $(df -T "$MINI_ROOT" | tail -n 1)"; echo "adm: $ADM"; echo "guard: clean (before the lease)"
  echo "top CPU at start:"; ps -eo pid,ni,psr,pcpu,args --sort=-pcpu | head -n 6 | cut -c1-160; } > "$OUTD/mini/start.txt"
readback "$OUTD/mini/start.txt" "read-back at start"
say "start: OUT=$MINI_OUT threads $MINI_CPUS until $MINI_UNTIL; $SCOPE_NOTE"
export CPUS=$MINI_CPUS NIGHT_DEADLINE=$UNTIL_E NIGHT_LOCK="$MINI_ROOT/timed.lock" SCORE_NOISE="$OUTD/mini/noise-slice.jsonl" MINI_GATE_LOG="$OUTD/mini/gate.log" MINI_OUT_DIR="$OUTD"
setsid ${SCOPE[@]+"${SCOPE[@]}"} taskset -c "$MINI_CPUS,$MINI_HARNESS_CPUS" bash "$STUDY/$MINI_RUNNER" > "$OUTD/mini/run_ab.out" 2>&1 < /dev/null &
RUNPID=$!
sleep 1
[ -e "/proc/$RUNPID" ] || { cat "$OUTD/mini/run_ab.out" >&2; die "run_ab.sh did not stay alive (see $OUTD/mini/run_ab.out)" 1; }
st=$(cat "/proc/$RUNPID/stat"); read -r _s _pp _pg SID _rest <<< "${st##*) }"
taskset -c "$MINI_HARNESS_CPUS" nice -n 10 python3 -I "$H/mini_watch.py" --sid "$SID" --until "$UNTIL_E" --out "$OUTD/mini" --cpus "$MINI_CPUS" --job "$MINI_JOB" --kit "$MINI_KIT/lanes.py" \
  --stop-files "$MINI_ROOT/STOP,$LANE_ROOT/STOP,$OUTD/STOP" --noise-src "$MINI_NOISE_SRC" --noise-dst "$OUTD/mini/noise-slice.jsonl" --dma-us "$MINI_DMA_US" > "$OUTD/mini/watch.out" 2>&1 < /dev/null &
WPID=$!
wait "$RUNPID"; rc=$?
kill "$WPID" 2> /dev/null; wait "$WPID" 2> /dev/null
readback "$OUTD/mini/end.txt" "read-back at end"
V=$OUTD/ab-score.md
if [ -s "$V" ]; then gl="weak/invalid figures: $(grep -c . "$OUTD/weak.txt" 2> /dev/null || echo na)"; else gl="no ab-score.md"; fi
stopped=no; [ -s "$OUTD/mini/STOPPED" ] && stopped="yes ($(tail -n 1 "$OUTD/mini/STOPPED" | cut -c1-120))"
echo "VERDICT: $V | run_ab.sh rc=$rc | ${gl:-GATE line not found} | stopped by the watcher: $stopped"
say "ended rc=$rc; verdict file $V; ${gl:-no GATE line}"
exit $rc
