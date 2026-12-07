#!/usr/bin/env bash
# mini_dry.sh [native|jvm|all] (2026-11-15; REMOVE WHEN: the post4-glue-ab-mini study is finished). ON THE MINI: the wiring test of the registered dry.sh on the mini's own software and hardware, UNTIMED, nothing here is a timing claim.
# Refuses (exit 4) unless the lane kit's guard prints 'guard: clean' and a solo lease is granted. Steps: static checks, the sha256 lists, the study-local uv cache (the study's only network use: the pinned numpy, pyarrow, pandas and for the
# JVM family JPype1 are resolved online once, then the same imports --offline), the systemd scope, the two P threads, /dev/cpu_dma_latency, the unzip shim, the JDK for the JVM family, then the study's OWN dry.sh (unchanged: every unit of the
# family at smoke scale, 2 rounds, A/B/Z, the probe step and the full check; it runs on cores 14,15, E cores that are idle here, which is right for a wiring test) and writes $MINI_ROOT/dry/MINI-DRY-OK-<family> (with the sha256 of SHA256SUMS.mini).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/mini_env.sh" || exit 1
. "$STUDY/env.sh" || exit 1
FAM=${1:-all}; case $FAM in native|jvm|all) ;; *) echo "usage: mini_dry.sh [native|jvm|all]" >&2; exit 2;; esac
STATUS=${MINI_STATUS:-$HOME/STATUS.txt}
say() { echo "[$(date -Is)] STUDY DRY (post4) $*" >> "$STATUS"; }
die() { echo "mini_dry.sh: $*" >&2; say "FAILED: $*"; exit "${2:-1}"; }
step() { echo; echo "== $*"; }
cd "$STUDY" || exit 1
for f in "$MINI_ROOT/STOP" "$LANE_ROOT/STOP"; do [ ! -e "$f" ] || die "kill switch $f exists" 4; done
g=$(python3 -I "$MINI_KIT/lanes.py" guard 2>&1); grc=$?
if [ "$grc" != 0 ] || ! printf '%s\n' "$g" | grep -qx 'guard: clean'; then printf '%s\n' "$g" >&2; die "REFUSED: the guard does not print 'guard: clean' (rc $grc): the mini is not idle" 4; fi
ADM=$(python3 -I "$MINI_KIT/lanes.py" solo-admit --job "$MINI_JOB-dry" --pid $$ --ttl 7200) || die "REFUSED: solo lease: $ADM" 4
trap 'python3 -I "$MINI_KIT/lanes.py" solo-release --job "$MINI_JOB-dry" > /dev/null 2>&1' EXIT
say "start family $FAM (the guard is clean, $ADM)"
HARN="taskset -c $MINI_HARNESS_CPUS nice -n 19"
UVQ="uv run --no-project --offline --python 3.12"
mkdir -p "$HOME/build-scratch" "$MINI_ROOT/dry" "$GLUE_WORK"
step "1. static: bash -n and compile()"
for f in "$STUDY"/{env,prep,run_one,run_ab,dry,get_candidate,get_published}.sh "$H"/{mini_env,night_lib_mini,mini_run,mini_dry,mini_deploy,mini_queue}.sh; do [ -f "$f" ] || continue; bash -n "$f" || die "bash -n $f failed"; done
$HARN $UVQ python -I -c 'import sys
for f in sys.argv[1:]:
    compile(open(f).read(), f, "exec")
print("compile ok")' "$STUDY/post4_ab.py" "$STUDY/score.py" "$STUDY/estimate.py" "$H/mini_watch.py" "$H/bin/unzip" || die "compile failed"
step "2. sha256 lists"
( cd "$STUDY" && sha256sum -c --quiet SHA256SUMS ) && ( cd "$H" && sha256sum -c --quiet SHA256SUMS.mini ) && ( cd "$MINI_ROOT" && sha256sum -c --quiet DEPLOY.sha256 ) || die "a sha256 list does not match"
echo "sha256 lists ok (study, mini scripts, deployed files incl. the wheels)"
step "3. uv: the pinned packages into the study-local cache (the study's only network use), then offline"
WITH_N=(--with "numpy==$NP" --with "pyarrow==$PA" --with "pandas==$PD")
$HARN env UV_PYTHON_DOWNLOADS=never uv run --no-project --python 3.12 "${WITH_N[@]}" python -I -c 'import numpy, pyarrow, pandas; print("online warm:", numpy.__version__, pyarrow.__version__, pandas.__version__)' || die "cannot resolve numpy/pyarrow/pandas online into $UV_CACHE_DIR"
$HARN $UVQ "${WITH_N[@]}" python -I -c 'import numpy, pyarrow, pandas, sys; assert (numpy.__version__, pyarrow.__version__, pandas.__version__) == tuple(sys.argv[1:4]); print("offline ok")' "$NP" "$PA" "$PD" || die "the pinned packages do not resolve with --offline after the warm-up"
if [ "$FAM" != native ]; then
  $HARN env UV_PYTHON_DOWNLOADS=never uv run --no-project --python 3.12 --with "JPype1==$JP" python -I -c 'import jpype; print("online warm: JPype1", jpype.__version__)' || die "cannot resolve JPype1==$JP online"
  $HARN $UVQ --with "JPype1==$JP" python -I -c 'import jpype, sys; assert jpype.__version__ == sys.argv[1]; print("offline ok: JPype1", jpype.__version__)' "$JP" || die "JPype1 does not resolve with --offline"
fi
step "4. systemd scope, threads, cpu_dma_latency, unzip shim, JDK"
if systemd-run --user --scope --quiet --collect -p MemoryMax=64M -p MemorySwapMax=0 -- true; then echo "systemd-run --user --scope with MemoryMax works"; else echo "WARNING: systemd-run --user --scope failed: mini_run.sh will run WITHOUT the ${MINI_CAP_GB}G cap"; fi
read -r C1 C2 <<< "${MINI_CPUS//,/ }"
taskset -c "$MINI_CPUS" true || die "taskset -c $MINI_CPUS failed"
for c in $C1 $C2; do cat /sys/devices/system/cpu/cpu$c/thermal_throttle/core_throttle_total_time_ms > /dev/null || die "no thermal_throttle file for cpu$c (run_ab.sh reads it)"; done
echo "threads $MINI_CPUS: siblings $(cat /sys/devices/system/cpu/cpu$C1/topology/thread_siblings_list) and $(cat /sys/devices/system/cpu/cpu$C2/topology/thread_siblings_list) (idle); no_turbo=$(cat /sys/devices/system/cpu/intel_pstate/no_turbo)"
[ "$(cat /sys/devices/system/cpu/intel_pstate/no_turbo)" = 1 ] || die "turbo is on: the timed run would refuse"
[ "$(command -v unzip)" = "$H/bin/unzip" ] || die "unzip resolves to $(command -v unzip), not the shim"
if [ "$FAM" != native ]; then   # the JVM wheel ships its own JRE (arcadedb/jre, a jlink image): no system JDK is needed or used (README amendment 3); the dry run's prep.sh unpacks it
  bash "$STUDY/prep.sh" A > /dev/null 2>&1 || die "prep.sh A failed: the JVM wheel cannot be unpacked"
  JRE=$BASE/x/A-jvm/arcadedb/jre/bin/$(printf 'ja%s' va)
  [ -x "$JRE" ] || die "no bundled JRE at $JRE"
  "$JRE" -version 2>&1 | head -n 2
fi
UNITS_N=$(cut -f2 "$STUDY/figures.tsv" | sort -u | grep '^n_' | tr '\n' ' '); UNITS_J=$(cut -f2 "$STUDY/figures.tsv" | sort -u | grep '^j_' | tr '\n' ' ')
SUMS=$(sha256sum "$H/SHA256SUMS.mini" | cut -d' ' -f1)
run_family() { # run_family native|jvm UNITS STATIC
  local be=$1 units=$2 static=$3
  step "5. dry.sh ($be units: $units)"
  DRY_UNITS="$units" DRY_STATIC=$static $HARN bash "$STUDY/dry.sh" > "$STUDY/dry-run-mini-$be.out" 2>&1; local rc=$?
  tail -n 30 "$STUDY/dry-run-mini-$be.out"
  [ "$rc" = 0 ] || die "dry.sh ($be) failed (rc $rc): see $STUDY/dry-run-mini-$be.out"
  printf 'dry ok %s family %s units %s sums=%s\n' "$(date -Is)" "$be" "$units" "$SUMS" > "$MINI_ROOT/dry/$MINI_DRY_MARK-$be"
  say "ok: family $be, marker $MINI_ROOT/dry/$MINI_DRY_MARK-$be"
}
case $FAM in
  native) run_family native "$UNITS_N" 1;;
  jvm) run_family jvm "$UNITS_J" 1;;
  all) run_family native "$UNITS_N" 1; run_family jvm "$UNITS_J" 0;;
esac
echo "mini_dry.sh ok ($FAM)"
