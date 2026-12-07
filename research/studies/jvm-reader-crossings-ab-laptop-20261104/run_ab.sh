#!/usr/bin/env bash
# REMOVE WHEN: the jvm-reader-crossings-ab-laptop-20261104 study (README in this folder) is finished and its verdict is posted on ArcadeData/arcadedb-python PR 233 (issue 227). Adapted from ../jvm-readpath-glue-ab-laptop-20261103/run_ab.sh (2026-11-04); changes: ONE wheel tree + the PR's overlay file (env.sh, prep.sh), three units (the probe's create_vertices shapes), file names bv.<arm>.<unit>.<k>.
# run_ab.sh (timed): record, row and result-set readers on the JVM wheel (Document.to_dict, Result.to_dict, property names, ResultSet iteration); arms A = the main CI JVM wheel (1b315c1318), B = the CI JVM wheel of PR 233's head (ReaderCalls bridge class), Z = A again (the A/A control). One run = one fresh process of bench.py UNIT.
# Protocol: one ROUND = all units x all arms inside ONE hold of the shared timed lock (night_lib.sh night_take/night_release); arm order even rounds A B Z, odd rounds Z B A (round 0 dropped by ab.py); night_arm_gate before every timed arm;
#   ab.py --noise ~/build-scratch/laptop_noise.jsonl per comparison, unit and figure (to_jsonl.py: fig-BvA-*, fig-ZvA-*); score.py applies README.md's pre-written rule. Rounds 0..NROUNDS (default 12), then +2 rounds while score.py says WEAK (a deciding figure with < 10 clean pairs), at most MAXR (default 24).
# Deadline: $OUT/deadline (epoch seconds; the queue's NIGHT_DEADLINE wins and is stored; by hand without one: tomorrow 01:30 KST): no round starts after it; a round that cannot finish by DEADLINE + 30 min (night_gate gave up) is deleted whole and the script exits 75 (start it again).
# At every start a round with only some of its runs finished is deleted too. Exit 0 = ALLDONE (ab-score.md says the verdict, or WEAK at the cap: rerun), 75 = paused at the deadline, 1 = refused (pinned file or wheel hash) or 3 runs in a row without CHECK ok, 2 = round 0 failed its checks, 4 = a RESULT row carries another cfg= than its arm intends, 5 = score.py could not read the runs (no figure of the declared roles, or the control declared in arms.txt does not match the runs): no verdict, no ALLDONE.
# Env: OUT (default ./ab), NROUNDS, MAXR, ARMS_RUN (default "A B Z"), UNITS_RUN (default all), CPUS (default 6,7; dry runs 14,15), NIGHT_DRY=1 (no gates), NIGHT_LOCK (dry runs: a throwaway), BV_SCALE and BV_REPS (bench.py; dry.sh sets small ones), BV_CONTROL (json = control json_list_us, the default; conv = control conv_ctl_us, ab-r3; written to arms.txt as `control figure:`, read by score.py).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"; . "$H/../laptop-night-queue-20261022/night_lib.sh"
N=${NROUNDS:-12}; MAX=${MAXR:-24}; [ "$MAX" -lt "$N" ] && MAX=$N
O=${OUT:-$H/ab}; case $O in /*) ;; *) O=$H/$O;; esac; mkdir -p "$O" "$WORK0"; TOOLS=$H/../../tools; CPUS=${CPUS:-6,7}; export CPUS CS_FROM_RUN_AB=1; T0=${CPUS%,*}; T1=${CPUS#*,}; NOISE=${NOISE:-$HOME/build-scratch/laptop_noise.jsonl}
if [ -n "${NIGHT_DEADLINE:-}" ]; then echo "$NIGHT_DEADLINE" > "$O/deadline"; else [ -s "$O/deadline" ] || date -d 'tomorrow 01:30' +%s > "$O/deadline"; fi
NIGHT_DEADLINE=$(cat "$O/deadline"); export NIGHT_DEADLINE
read -ra AR <<< "${ARMS_RUN:-$ARMS_ALL}"; NA=${#AR[@]}; read -ra UN <<< "${UNITS_RUN:-$UNITS_ALL}"; NU=${#UN[@]}; NR=$((NA * NU))
case $BV_CONTROL in conv) CTLFIG=conv_ctl_us;; json) CTLFIG=json_list_us;; *) echo "BV_CONTROL must be json or conv: stop"; exit 1;; esac
( cd "$H" && nice -n 19 sha256sum -c --quiet SHA256SUMS ) || { echo "pinned file changed: stop"; exit 1; }
nice -n 19 bash "$H/prep.sh" || exit 1   # wheel and trees against pinned.env (prints "trees ok")
{ echo "label A: main CI JVM wheel built from $MAIN_SHA (run $RUN_A)"; echo "label B: CI JVM wheel of PR 233 head $PR_HEAD (run $RUN_B)"; echo "wheel A $WHEEL_A sha256 $SHA_WHEEL_A"; echo "wheel B $WHEEL_B sha256 $SHA_WHEEL_B"; echo "engine jars sha256 (all jars but the bridge jar, same in both trees): $JARS_SHA; JRE $JRE_SHA; bridge jar A $BRIDGE_SHA_A, B $BRIDGE_SHA_B"; echo "tree A $TREE_A sha $TREE_SHA_A; tree B $TREE_B sha $TREE_SHA_B"
  for a in "${AR[@]}"; do echo "arm $a: tree $(arm_tree "$a") expected cfg=$(arm_cfg "$a")"; done
  echo "units ${UN[*]}; BV_SCALE $BV_SCALE; BV_REPS $BV_REPS (timed passes per figure after one warm-up pass)"; echo "control figure: $CTLFIG (BV_CONTROL $BV_CONTROL)"; echo "cpus $CPUS; $(uname -r); $(grep -m1 'model name' /proc/cpuinfo)"
  echo "rounds $N cap $MAX; deadline $(date -d @"$NIGHT_DEADLINE" '+%F %T')"; cat "$H/SHA256SUMS"; } 2> /dev/null > "$O/arms.txt"
thr() { echo $(( $(cat /sys/devices/system/cpu/cpu$T0/thermal_throttle/core_throttle_total_time_ms) + $(cat /sys/devices/system/cpu/cpu$T1/thermal_throttle/core_throttle_total_time_ms) )); }
temp() { night_temp_c || echo 0; }   # by thermal-zone TYPE (night_lib.sh)
order() { local k=$1 a; if [ $((k % 2)) = 0 ]; then echo "${AR[@]}"; else for ((i = NA - 1; i >= 0; i--)); do printf '%s ' "${AR[$i]}"; done; echo; fi; }
unit_files() { ls "${O:?}"/bv.[A-Z].*."$1".meta 2>/dev/null | wc -l; }
drop_unit() { rm -f "${O:?}"/bv.[A-Z].*."${1:?}".txt "${O:?}"/bv.[A-Z].*."${1:?}".meta; }
sweep() { local f p k; for f in "$O"/bv.*.meta; do [ -e "$f" ] || continue; p=$(basename "$f" .meta); k=${p##*.}
  [ "$(unit_files "$k")" = "$NR" ] || { echo "$(date +%T) round $k incomplete from an earlier start: deleted"; drop_unit "$k"; }; done; }
analyse() { python3 "$H/to_jsonl.py" "$O"; : > "$O/ab.txt"
  for j in "$O"/fig-*.jsonl; do [ -e "$j" ] || continue; f=$(basename "$j" .jsonl)
    { echo "== $f"; python3 "$TOOLS/ab.py" "$j" --noise "$NOISE" 2>&1; } >> "$O/ab.txt"; done
  python3 -I "$H/score.py" "$O" > "$O/score.out" 2>&1; SCORE_RC=$?; }
FAILS=0; SCORE_RC=0
timed() { local arm=$1 unit=$2 k=$3 f=$O/bv.$1.$2.$3 t0 p0 m0 rc want n bad
  [ -s "$f.txt" ] && [ -s "$f.meta" ] && return 0
  [ "${GATE:-1}" = 1 ] && { night_arm_gate || return 1; }
  t0=$(date +%s.%N); p0=$(temp); m0=$(thr); CPUS=$CPUS GATE=0 "$H/run_one.sh" "$arm" "$unit" > "$f.txt"; rc=$?; [ $rc = 3 ] && return 1
  echo "{\"t0\": $t0, \"t1\": $(date +%s.%N), \"pkg_c\": $p0, \"throttle_ms\": $(( $(thr) - m0 ))}" > "$f.meta"
  want=$(arm_cfg "$arm"); n=$(grep -a -c '^RESULT ' "$f.txt"); bad=$(grep -a '^RESULT ' "$f.txt" | grep -a -v -c " cfg=$want\$")
  if [ "$n" -gt 0 ] && [ "$bad" -ne 0 ]; then echo "WRONG CONFIG: arm $arm wants cfg=$want: $(grep -a '^RESULT ' "$f.txt" | grep -a -v " cfg=$want\$" | head -1)"; night_release; exit 4; fi
  if grep -a -q "^CHECK ok $unit\$" "$f.txt"; then FAILS=0; else FAILS=$((FAILS + 1)); echo "$(date +%T) $arm $unit round $k: no CHECK ok ($FAILS in a row)"; fi
  echo "$(date +%T) $arm $unit round $k done"; [ "$FAILS" -ge 3 ] && { echo "3 runs in a row without CHECK ok: stop"; night_release; exit 1; }; return 0; }
round() { local k=$1 a u
  [ "$(unit_files "$k")" = "$NR" ] && return 0
  night_take || { echo "$(date +%T) deadline: round $k not started"; exit 75; }
  for u in "${UN[@]}"; do for a in $(order "$k"); do timed "$a" "$u" "$k" || { night_release; drop_unit "$k"; echo "$(date +%T) round $k dropped (deadline + 30 min)"; analyse; exit 75; }; done; done
  night_release
  if [ "$k" = 0 ]; then for u in "${UN[@]}"; do for a in "${AR[@]}"; do grep -a -q "^CHECK ok $u\$" "$O/bv.$a.$u.0.txt" || { echo "$(date +%T) round 0 failed its checks (arm $a, unit $u)"; exit 2; }; done; done; fi; }
sweep
for k in $(seq 0 "$N"); do round "$k"; done
analyse; k=$N
while [ "$k" -lt "$MAX" ] && [ "$SCORE_RC" = 3 ]; do round $((k + 1)); [ "$((k + 2))" -le "$MAX" ] && round $((k + 2)); k=$((k + 2)); analyse; done
if [ "$SCORE_RC" = 5 ]; then echo "SCORE ERROR: score.py could not read the runs (no verdict, no ALLDONE):"; cat "$O/score.out"; exit 5; fi
cat "$O/ab-score.md" 2> /dev/null; [ "$SCORE_RC" = 4 ] && echo "INVALID: the A/A control is not clean: rerun, report nothing"; grep -E "COLLISION" "$O/ab.txt" | grep -v "^collision check"; echo ALLDONE
