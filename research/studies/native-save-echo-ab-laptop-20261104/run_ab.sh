#!/usr/bin/env bash
# REMOVE WHEN: the native-save-echo-ab-laptop-20261104 study (README in this folder) is finished and its verdict is posted on ArcadeData/arcadedb-python issue 245 / PR 246 and folded into DECISIONS.
# run_ab.sh (timed): native save() of a saved record: small (the #202 figure) and medium (the #194 workload, 20 properties plus a 768-float vector) records, one property changed, plus insert saves and a point read as controls (save_echo_ab.py). Arms: A = the CI native wheel of main (wheel.env) with PR 194 head ea2b429's records.py and database.py overlaid, B = A's tree with only _native/records.py replaced by PR 246's (env.sh; libarcadedb.so byte-identical), Z = A again (the A/A control).
# Figures per process: save_us, save_medium_us (gating), insert_save_us, insert_save_medium_us, ctl_first_us (controls), save_vec_us (info). Ratios B/A and Z/A (< 1 = faster); score.py implements the README's rule (SHIP / DROP / GRAY, INVALID, WEAK).
# One UNIT = one round, all three arms, under ONE hold of the shared timed lock (night_lib.sh night_take/night_release). night_arm_gate (night_lib.sh) runs before every timed arm: night_gate, then the arms after the first wait until the package is within 2 C of the first arm's start temperature (cap NIGHT_COOL_CAP_S, default 120 s).
# Arm order in a round: "ABZ" rotated by (k/2) positions and REVERSED on odd rounds (ABBA); round 0 is dropped by ab.py (warm-up). Stop rule (score.py exit 3 = WEAK): rounds 0..NROUNDS (default 12), then +2 rounds until the WEAK conditions clear, at most round MAXR (default 24). INVALID (score.py exit 4: the A/A control is not clean, a COLLISION) is NOT topped up: the study stops, reports nothing and is rerun whole later.
# Deadline: no unit starts after $NIGHT_DEADLINE (the queue's; by hand without one: now + 12 h); a unit that cannot finish by DEADLINE + 30 min is deleted whole and the script exits 75; at every start an incomplete unit is deleted. Finished units are skipped (resumable).
# Exit 0 = ALLDONE (ab-score.md says the verdict, or WEAK at the cap, or INVALID), 75 = paused, 1 = refused (a pinned file or tree changed) / three runs in a row without CHECK ok / score.py crashed, 2 = round 0 failed its checks.
# Env: OUT (default $RUN of env.sh: ab, relative to this folder), NROUNDS, MAXR, CPUS (default 6,7; dry runs 14,15), NIGHT_DRY=1 (no gates, no cool-down), NIGHT_LOCK (dry runs: a throwaway), K / SAVE_N / MED_N / INS_N / FIRST_N (dry runs: smaller shapes).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1; . "$H/../laptop-night-queue-20261022/night_lib.sh"
export NIGHT_DEADLINE=${NIGHT_DEADLINE:-$(( $(date +%s) + 43200 ))}
N=${NROUNDS:-12}; MAX=${MAXR:-24}; [ "$MAX" -lt "$N" ] && MAX=$N
CPUS=${CPUS:-6,7}; T0=${CPUS%,*}; T1=${CPUS#*,}; export CPUS; export CS_FROM_RUN_AB=1   # run_one.sh refuses cores 6,7 without it
O=${OUT:-$RUN}; case $O in /*) ;; *) O=$H/$O;; esac; D=$O/ab; mkdir -p "$D" "$WORK"
nice -n 19 bash "$H/prep.sh" || exit 1
( cd "$H" && nice -n 19 sha256sum -c --quiet SHA256SUMS ) || { echo "pinned file changed: stop"; exit 1; }
printf 'label A: %s\nlabel B: %s\nlabel Z: A again\narm A: CI native wheel of main %s (CI run %s), wheel %s (sha256 %s), tree %s (tree sha %s), overlaid with PR 194 head %s: records.py sha256 %s, database.py sha256 %s\narm B: arm A tree with only _native/records.py of PR 246 head %s (records.py sha256 %s), tree %s (tree sha %s)\narm Z: A again (A/A control)\nlibarcadedb.so sha256: A %s, B %s\nisolate args %s\npython %s, numpy %s\nrecords K %s, loop sizes save %s medium %s insert %s first %s\ncpus %s; %s; %s; rounds %s cap %s; deadline %s; started %s\n' \
  "$LABEL_A" "$LABEL_B" "$MAIN_SHA" "$CI_RUN" "$WHEEL_A" "$SHA_WHEEL_A" "$TREE_A" "$TREE_SHA_A" "$BASE_HEAD" "$RECORDS_A" "$DATABASE_A" "$PR_HEAD" "$RECORDS_B" "$TREE_B" "$TREE_SHA_B" "$(sha256sum "$TREE_A/arcadedb/_native/libarcadedb.so" | cut -d' ' -f1)" "$(sha256sum "$TREE_B/arcadedb/_native/libarcadedb.so" | cut -d' ' -f1)" "$ISOLATE_ARGS" "$PYV" "$NP_" "${K:-1000}" "${SAVE_N:-20000}" "${MED_N:-4000}" "${INS_N:-4000}" "${FIRST_N:-20000}" "$CPUS" "$(uname -r)" "$(grep -m1 'model name' /proc/cpuinfo)" "$N" "$MAX" "$(date -d @"$NIGHT_DEADLINE" '+%F %T')" "$(date '+%F %T')" > "$O/arms.txt"
cat "$H/SHA256SUMS" >> "$O/arms.txt"
thr() { echo $(( $(cat /sys/devices/system/cpu/cpu$T0/thermal_throttle/core_throttle_total_time_ms) + $(cat /sys/devices/system/cpu/cpu$T1/thermal_throttle/core_throttle_total_time_ms) )); }
temp() { night_temp_c || echo 0; }   # by thermal-zone TYPE (night_lib.sh)
perm() { local a=$1 k=$2 s r; s=$(( (k / 2) % ${#a} )); r="${a:s}${a:0:s}"; [ $((k % 2)) = 1 ] && r=$(printf '%s' "$r" | rev); echo "$r"; }
timed_done() { local k=$1 a; for a in A B Z; do [ -s "$D/sve.$a.$k.txt" ] && [ -s "$D/sve.$a.$k.meta" ] || return 1; done; }
drop_unit() { local k=$1 a; for a in A B Z; do rm -f "${D:?}/sve.$a.$k.txt" "${D:?}/sve.$a.$k.meta"; done; }
sweep() { local f p k; for f in "$D"/*.txt "$D"/*.meta; do [ -e "$f" ] || continue; p=$(basename "${f%.*}"); k=${p##*.}
  timed_done "$k" || { echo "$(date +%T) round $k incomplete from an earlier start: deleted"; drop_unit "$k"; }; done; }
last_round() { local f k m=-1 p; for f in "$D"/*.meta; do [ -e "$f" ] || continue; p=$(basename "${f%.meta}"); k=${p##*.}; [ "$k" -gt "$m" ] && m=$k; done; echo "$m"; }
analyse() { # ab.py figures, ab-score.md, ab.txt, weak.txt; under the lock when it is free (the queue may be timing), at low priority
  if night_take; then nice -n 19 python3 -I "$H/score.py" "$O" > "$O/score.out" 2>&1; SCORE_RC=$?; night_release; else nice -n 19 python3 -I "$H/score.py" "$O" > "$O/score.out" 2>&1; SCORE_RC=$?; fi; }
FAILS=0; SCORE_RC=0
timed() { # arm k: 0 done, 1 night_arm_gate gave up (drop the unit); exits 1 after three runs in a row without CHECK ok
  local arm=$1 k=$2 f=$D/sve.$1.$2 t0 p0 m0
  [ -s "$f.txt" ] && [ -s "$f.meta" ] && return 0
  night_arm_gate || return 1
  p0=$(temp); m0=$(thr); t0=$(date +%s.%N)
  RAW="$f.raw" "$H/run_one.sh" "$arm" > "$f.txt" 2>&1
  echo "{\"t0\": $t0, \"t1\": $(date +%s.%N), \"pkg_c\": $p0, \"throttle_ms\": $(( $(thr) - m0 ))}" > "$f.meta"
  if grep -a -q "^CHECK ok nativesave" "$f.txt"; then FAILS=0; else FAILS=$((FAILS + 1)); echo "$(date +%T) $arm round $k: no CHECK ok ($FAILS in a row; see $f.txt)"; fi
  echo "$(date +%T) $arm round $k done"
  [ "$FAILS" -ge 3 ] && { echo "3 runs in a row without CHECK ok: stop; outputs in $D"; night_release; exit 1; }
  return 0; }
round() { # k
  local k=$1 a
  timed_done "$k" && return 0
  night_take || { echo "$(date +%T) deadline: round $k not started"; analyse; exit 75; }
  for a in $(perm ABZ "$k" | grep -o .); do
    timed "$a" "$k" || { night_release; drop_unit "$k"; echo "$(date +%T) round $k dropped (deadline + 30 min)"; analyse; exit 75; }
  done
  night_release
  if [ "$k" = 0 ]; then for a in A B Z; do grep -a -q "^CHECK ok nativesave" "$D/sve.$a.0.txt" || { echo "$(date +%T) round 0 failed its checks (arm $a)"; exit 2; }; done; fi; }
sweep
for k in $(seq 0 "$N"); do round "$k"; done
while :; do
  analyse; [ $SCORE_RC = 0 ] && break
  [ $SCORE_RC = 4 ] && { echo "INVALID (the A/A control is not clean or a COLLISION): no top-up rounds, nothing to report, rerun the whole study later; see $O/weak.txt"; break; }
  [ $SCORE_RC = 3 ] || { echo "score.py failed (rc $SCORE_RC): see $O/score.out"; exit 1; }
  a=$(last_round); [ "$a" -ge "$MAX" ] && break
  for k in $((a + 1)) $((a + 2)); do [ "$k" -le "$MAX" ] && round "$k"; done
done
echo "rounds 0..$(last_round); weak list ($O/weak.txt):"; cat "$O/weak.txt"; grep -E "^==|clean pairs|VERDICT|median" "$O/ab.txt"; echo ALLDONE
