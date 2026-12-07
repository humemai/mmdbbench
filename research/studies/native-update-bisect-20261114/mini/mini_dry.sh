#!/usr/bin/env bash
# mini_dry.sh (2026-11-14; REMOVE WHEN: the native-update-bisect study is finished). ON THE MINI: the wiring test of dry.sh on the mini's own hardware, UNTIMED, nothing here is a timing claim. Refuses (exit 4) unless the lane kit's guard prints 'guard: clean'.
# Steps: static checks (bash -n, compile), the three sha256 lists, the one network use of the study (the numpy wheel into the study-local uv cache, then the same command with --offline), the systemd scope, the two P threads and /dev/cpu_dma_latency,
# the unzip shim, prep.sh all (unzip, sha256 of the wheels, tree pins under en_US.UTF-8, the engine identity guard), the selfchecks, then run_ab.sh at smoke scale (rounds 0 and 1, unit n_crudcell, five arms, on the P threads, NIGHT_DRY, no gates),
# the checks of dry.sh (CHECK ok, RESULT and PARITY lines, one digest per figure across the arms, engine_settings), and ONE full-scale untimed process of arm A with its real seconds, which feed estimate_mini.py --p-seconds.
# Writes $MINI_ROOT/dry/MINI-DRY-OK (with the sha256 of SHA256SUMS.mini: a changed mini script invalidates it; mini_run.sh refuses without it). A solo lease of its own is held while it runs. Exit 0 = all passed.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/mini_env.sh" || exit 1
. "$STUDY/env.sh" || exit 1   # PYV, NP (the study's pins); BASE and WORK come from NUB_BASE and NUB_WORK of mini_env.sh
STATUS=${MINI_STATUS:-$HOME/STATUS.txt}
say() { echo "[$(date -Is)] STUDY DRY $*" >> "$STATUS"; }
die() { echo "mini_dry.sh: $*" >&2; say "FAILED: $*"; exit "${2:-1}"; }
step() { echo; echo "== $*"; }
cd "$STUDY" || exit 1
for f in "$MINI_ROOT/STOP" "$LANE_ROOT/STOP"; do [ ! -e "$f" ] || die "kill switch $f exists" 4; done
g=$(python3 -I "$MINI_KIT/lanes.py" guard 2>&1); grc=$?
if [ "$grc" != 0 ] || ! printf '%s\n' "$g" | grep -qx 'guard: clean'; then printf '%s\n' "$g" >&2; die "REFUSED: the guard does not print 'guard: clean' (rc $grc): the mini is not idle" 4; fi
ADM=$(python3 -I "$MINI_KIT/lanes.py" solo-admit --job "$MINI_JOB-dry" --pid $$ --ttl 3600) || die "REFUSED: solo lease: $ADM" 4
trap 'python3 -I "$MINI_KIT/lanes.py" solo-release --job "$MINI_JOB-dry" > /dev/null 2>&1' EXIT
say "start (the guard is clean, $ADM)"
HARN="taskset -c $MINI_HARNESS_CPUS nice -n 19"
UVQ="uv run --no-project --offline --python 3.12"
DRY_N=1; [ "${MINI_VARIANT:-}" = spread ] && DRY_N=2   # the last smoke round; run_spread.sh needs an even NROUNDS
step "1. static: bash -n and compile()"
for f in "$STUDY"/{env,env-rebuild,env-spread,fetch,fetch-rebuild,fetch-spread,prep,prep_spread,run_one,run_one_spread,run_ab,run_spread,dry,dry_spread,prs_between}.sh "$MINI_DIR"/{mini_env,night_lib_mini,mini_run,mini_dry,mini_deploy,after_oltp_then_study}.sh; do bash -n "$f" || die "bash -n failed: $f"; done
$HARN $UVQ python -I -c 'import sys
for f in sys.argv[1:]:
    compile(open(f).read(), f, "exec")
print("compile ok")' "$STUDY/bisect_ab.py" "$STUDY/score.py" "$STUDY/estimate.py" "$STUDY/estimate_spread.py" "$STUDY/spread_order_check.py" "$STUDY/spread_fake_worker.py" "$MINI_DIR/mini_watch.py" "$MINI_DIR/estimate_mini.py" "$MINI_DIR/bin/unzip" || die "compile failed"
step "2. sha256 lists"
( cd "$STUDY" && sha256sum -c --quiet SHA256SUMS ) && ( cd "$MINI_DIR" && sha256sum -c --quiet SHA256SUMS.mini ) && ( cd "$MINI_ROOT" && sha256sum -c --quiet DEPLOY.sha256 ) || die "a sha256 list does not match"
echo "sha256 lists ok (study, mini scripts, deployed files incl. the four wheels)"
step "3. uv: the numpy wheel (the study's only network use), then offline"
$HARN env UV_PYTHON_DOWNLOADS=never uv run --no-project --python 3.12 --with "numpy==$NP" python -I -c 'import numpy; print("online warm: numpy", numpy.__version__)' || die "cannot resolve numpy==$NP online into $UV_CACHE_DIR (no network on the mini, or no cpython 3.12)"
$HARN $UVQ --with "numpy==$NP" python -I -c 'import numpy, sys; assert numpy.__version__ == sys.argv[1], numpy.__version__; print("offline: numpy", numpy.__version__)' "$NP" || die "numpy $NP does not resolve with --offline after the warm-up"
step "4. systemd scope, threads, cpu_dma_latency, unzip shim"
if systemd-run --user --scope --quiet --collect -p MemoryMax=64M -p MemorySwapMax=0 -- true; then echo "systemd-run --user --scope with MemoryMax works"; else echo "WARNING: systemd-run --user --scope failed: mini_run.sh will run WITHOUT the ${MINI_CAP_GB}G cap and record it"; fi
read -r C1 C2 <<< "${MINI_CPUS//,/ }"
taskset -c "$MINI_CPUS" true || die "taskset -c $MINI_CPUS failed"
for c in $C1 $C2; do cat /sys/devices/system/cpu/cpu$c/thermal_throttle/core_throttle_total_time_ms > /dev/null || die "no thermal_throttle file for cpu$c (run_ab.sh reads it)"; done
echo "threads $MINI_CPUS: siblings $(cat /sys/devices/system/cpu/cpu$C1/topology/thread_siblings_list) and $(cat /sys/devices/system/cpu/cpu$C2/topology/thread_siblings_list) (idle); no_turbo=$(cat /sys/devices/system/cpu/intel_pstate/no_turbo); gov=$(cat /sys/devices/system/cpu/cpu$C1/cpufreq/scaling_governor) epp=$(cat /sys/devices/system/cpu/cpu$C1/cpufreq/energy_performance_preference)"
[ "$(cat /sys/devices/system/cpu/intel_pstate/no_turbo)" = 1 ] || die "turbo is on: the timed run would refuse"
python3 -I -c 'import struct, sys
f = open("/dev/cpu_dma_latency", "wb", buffering=0); f.write(struct.pack("=i", int(sys.argv[1]))); f.close(); print("/dev/cpu_dma_latency: a", sys.argv[1], "us request can be written")' "$MINI_DMA_US" || echo "WARNING: /dev/cpu_dma_latency cannot be written: the watcher will record it as NOT held (the cell held ${MINI_DMA_US} us)"
[ "$(command -v unzip)" = "$MINI_DIR/bin/unzip" ] || die "unzip resolves to $(command -v unzip), not the shim"
step "5. prep.sh all (unzip, wheel sha256, tree pins, engine identity guard)"
$HARN bash "$STUDY/$MINI_PREP" all || die "$MINI_PREP failed"
step "6. selfchecks"
$HARN $UVQ --with "numpy==$NP" python -I "$STUDY/bisect_ab.py" --selfcheck || die "bisect_ab.py --selfcheck failed"
$HARN $UVQ python -I "$STUDY/score.py" --selftest || die "score.py --selftest failed"
$HARN $UVQ python -I "$STUDY/spread_order_check.py" || die "spread_order_check.py failed"
step "7. smoke run: rounds 0 to $DRY_N, unit n_crudcell, ${#MINI_ARMS} arms ($MINI_ARMS), threads $MINI_CPUS, no gates"
OUTD=mini-dry${MINI_VARIANT:+-$MINI_VARIANT}-$(date +%Y%m%d%H%M%S); log=$STUDY/$OUTD.run.out
NIGHT_DRY=1 NIGHT_LOCK=$MINI_ROOT/dry.lock CPUS=$MINI_CPUS NUB_SCALE=smoke NROUNDS=$DRY_N MAXR=$DRY_N OUT=$OUTD STUDY_UNITS="n_crudcell:$MINI_ARMS" SCORE_NOISE=none \
  taskset -c "$MINI_CPUS,$MINI_HARNESS_CPUS" bash "$STUDY/$MINI_RUNNER" > "$log" 2>&1 || true
tail -n 12 "$log"
echo "arms as recorded (the names must say what each arm is):"; grep -a '^arm ' "$STUDY/$OUTD/arms.txt" | cut -c1-220
D=$STUDY/$OUTD/ab
got=$(ls "$D"/*.txt 2> /dev/null | wc -l); want=$(( ${#MINI_ARMS} * (DRY_N + 1) )); [ "$got" = "$want" ] || die "$got run files, expected $want (see $log)"
for f in "$D"/*.txt; do
  grep -a -q '^CHECK ok n_crudcell$' "$f" || { grep -a -E '^(ERR|CHECK)' "$f" >&2 || true; die "no CHECK ok in $f (stderr: ${f%.txt}.err)"; }
  grep -a -q '^INFO engine_settings ' "$f" || die "no engine_settings line in $f"
done
F=$D/n_crudcell.A.1.txt
for fig in n_cmd_insert_cell n_cmd_read_cell n_cmd_update_cell n_cmd_delete_cell; do
  grep -a -q "^RESULT $fig " "$F" && grep -a -q "^PARITY $fig ok " "$F" || { grep -a -E "^(ERR|PARITY $fig )" "$F" >&2 || true; die "no RESULT and PARITY ok for $fig in $F"; }
done
for fig in n_cmd_neworder_cell n_cmd_payment_cell n_cell_build_s; do grep -a -q "^RESULT $fig " "$F" || die "no RESULT for $fig in $F"; done
for fig in n_cell_load warmup_state n_cell_orders_new n_cell_stock n_cell_orders_paid n_cell_payments; do grep -a -q "^PARITY $fig ok " "$F" || die "no PARITY ok for $fig in $F"; done
echo "table digests per arm after round 1 (one value per figure; a second value is a finding about that wheel):"
for fig in n_cmd_insert_cell n_cmd_update_cell n_cell_load n_cell_orders_new n_cell_stock n_cell_orders_paid n_cell_payments; do
  vals=$(for f in "$D"/*.1.txt; do { grep -a -h "^INFO digest $fig " "$f" || true; } | cut -d' ' -f4 | sed "s|^|$(basename "$f" .txt | cut -d. -f2) |"; done | sort | tr '\n' ' ')
  echo "  $fig: $vals"
done
echo "engine settings as the engine reported them (arm: text):"
for f in "$D"/n_crudcell.*.1.txt; do echo "  $(basename "$f" .txt | cut -d. -f2): $(grep -a -h '^INFO engine_settings ' "$f" | cut -c1-160)"; done
echo "cores the process saw (arm: INFO cell_load):"
for f in "$D"/n_crudcell.*.1.txt; do echo "  $(basename "$f" .txt | cut -d. -f2): $(grep -a -h '^INFO cell_load ' "$f" | cut -c1-200)"; done
grep -q '^Kept runs: ' "$STUDY/$OUTD/ab-score.md" || die "score.py did not read the smoke runs"
step "8. ONE full-scale untimed process of n_crudcell on arm A (threads $MINI_CPUS, the cell's 8g isolate heap)"
FW=$STUDY/$OUTD/cell-full-A.txt
t0=$(date +%s.%N)
CPUS=$MINI_CPUS NUB_SCALE=full NIGHT_DRY=1 taskset -c "$MINI_CPUS,$MINI_HARNESS_CPUS" bash "$STUDY/$MINI_ONE" n_crudcell A > "$FW" 2> "${FW%.txt}.err" || true
t1=$(date +%s.%N)
grep -a -q '^CHECK ok n_crudcell$' "$FW" || { grep -a -E '^(ERR|CHECK)' "$FW" >&2 || true; die "the full-scale process printed no CHECK ok (see $FW and ${FW%.txt}.err)"; }
PS=$(awk -v a="$t0" -v b="$t1" 'BEGIN { printf "%.1f", b - a }')
echo "  process seconds (incl. uv start): $PS s"
grep -a -E '^(RESULT n_cell_build_s|RESULT n_cmd_[a-z]+_cell |INFO cell_load|INFO engine_settings|PARITY)' "$FW" | cut -c1-200 | sed 's/^/  /'
step "9. the hours estimate with the real seconds per process"
$HARN $UVQ python -I "$MINI_ESTIMATE" --p-seconds "$PS" || die "$MINI_ESTIMATE failed"
mkdir -p "$MINI_ROOT/dry"
printf 'dry ok %s out %s p_seconds %s sums=%s\n' "$(date -Is)" "$OUTD" "$PS" "$(sha256sum "$MINI_DIR/SHA256SUMS.mini" | cut -d' ' -f1)" > "$MINI_ROOT/dry/$MINI_DRY_MARK"
say "ok: $OUTD (variant ${MINI_VARIANT:-none}), one full-scale process $PS s; marker $MINI_ROOT/dry/$MINI_DRY_MARK"
echo "mini_dry.sh ok: $STUDY/$OUTD"
