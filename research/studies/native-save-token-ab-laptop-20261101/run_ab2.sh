#!/usr/bin/env bash
# REMOVE WHEN: the native-save-token-ab-laptop study (README in this folder) is finished and its verdict is posted on the ArcadeData/arcadedb-python issue and PR of the save() lost-update fix and folded into DECISIONS.
# run_ab2.sh (timed), second run OUT=ab2: what the lazy record fingerprint of ArcadeData/arcadedb-python PR 194 (head 3492acb: src/arcadedb/_native/records.py and database.py) costs on reads and on save(). Arms: A = the CI native wheel of main 87ecaf0 (= 6ed82ec in src/ and native/), B = A's tree with only records.py and database.py replaced by the files of PR 194 head 3492acb
# (libarcadedb.so byte-identical), Z = A again (the A/A control). Figures per process (read_cost2.py): the 12 read figures and 2 controls of the first run, plus save_small_us and save_medium_us (lookup_by_rid + modify + set + save() inside an explicit transaction on every arm). Ratios B/A and Z/A (< 1 = faster); score.py implements the README's rule (reads as the first run, save figures: ACCEPTABLE or GRAY).
# One UNIT = one round, all three arms, under ONE hold of the shared timed lock (night_lib.sh night_take/night_release). night_arm_gate (night_lib.sh) runs before every timed arm: night_gate, then the arms after the first wait until the package
# is within 2 C of the first arm's start temperature (cap NIGHT_COOL_CAP_S, default 120 s). Arm order in a round: "ABZ" rotated by (k/2) positions and REVERSED on odd rounds (every pair in both orders in each block of two rounds, ABBA);
# round 0 is dropped by ab.py (warm-up). Stop rule (score.py): rounds 0..NROUNDS (default 12), then +2 rounds until every B/A figure has >= 10 clean pairs and a 95% CI width <= 0.08 and every A/A figure has >= 10 clean pairs, at most round MAXR (default 30).
# Deadline: no unit starts after $NIGHT_DEADLINE (the queue's; by hand without one: now + 12 h); a unit that cannot finish by DEADLINE + 30 min is deleted whole and the script exits 75; at every start an incomplete unit is deleted. Finished units are skipped (resumable).
# Exit 0 = ALLDONE (ab-score.md says whether it is weak at the cap), 75 = paused, 1 = refused (a pinned file or tree changed) / three runs in a row without CHECK ok / score.py crashed, 2 = round 0 failed its checks.
# Env: OUT (default $RUN of env2.sh: ab3 for the third run, relative to this folder), NROUNDS, MAXR, CPUS (default 6,7; dry runs 14,15), NIGHT_DRY=1 (no gates, no cool-down), NIGHT_LOCK (dry runs: a throwaway), NP / NT / NS / NJ / NV (dry runs: smaller op counts).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env2.sh" || exit 1; . "$H/../laptop-night-queue-20261022/night_lib.sh"
export NIGHT_DEADLINE=${NIGHT_DEADLINE:-$(( $(date +%s) + 43200 ))}
N=${NROUNDS:-12}; MAX=${MAXR:-${NROUNDS:-30}}; [ "$MAX" -lt "$N" ] && MAX=$N
CPUS=${CPUS:-6,7}; T0=${CPUS%,*}; T1=${CPUS#*,}; export CPUS; export CS_FROM_RUN_AB=1   # run_one2.sh refuses cores 6,7 without it
O=${OUT:-$RUN}; case $O in /*) ;; *) O=$H/$O;; esac; D=$O/ab; mkdir -p "$D" "$WORK"
nice -n 19 bash "$H/prep2.sh" || exit 1
( cd "$H" && nice -n 19 sha256sum -c --quiet SHA256SUMS2 ) || { echo "pinned file changed: stop"; exit 1; }
printf 'label A: %s\nlabel B: %s\nlabel Z: A again\narm A: %s, tree %s (tree sha %s, wheel sha256 %s, records.py sha256 %s)\narm B: %s, tree %s (tree sha %s, records.py sha256 %s)\narm Z: A again (A/A control)\nlibarcadedb.so sha256: A %s, B %s\nsave figures: yes (save_small_us, save_medium_us: lookup_by_rid + modify + set + save, explicit transaction)\nisolate args %s\npython %s, numpy %s\nop counts NP=%s NT=%s NS=%s NJ=%s NV=%s\ncpus %s; %s; %s; rounds %s cap %s; deadline %s; started %s\n' \
  "$LABEL_A" "$LABEL_B" "$DESC_A" "$TREE_A" "$TREE_SHA_A" "$SHA_WHEEL_A" "$RECORDS_A, database.py sha256 $DATABASE_A" "$DESC_B" "$TREE_B" "$TREE_SHA_B" "$RECORDS_B, database.py sha256 $DATABASE_B" "$(sha256sum "$TREE_A/arcadedb/_native/libarcadedb.so" | cut -d' ' -f1)" "$(sha256sum "$TREE_B/arcadedb/_native/libarcadedb.so" | cut -d' ' -f1)" "$ISOLATE_ARGS" "$PYV" "$NP_" "${NP:-30000}" "${NT:-3000}" "${NS:-60}" "${NJ:-100}" "${NV:-20000}" "$CPUS" "$(uname -r)" "$(grep -m1 'model name' /proc/cpuinfo)" "$N" "$MAX" "$(date -d @"$NIGHT_DEADLINE" '+%F %T')" "$(date '+%F %T')" > "$O/arms.txt"
cat "$H/SHA256SUMS2" >> "$O/arms.txt"
thr() { echo $(( $(cat /sys/devices/system/cpu/cpu$T0/thermal_throttle/core_throttle_total_time_ms) + $(cat /sys/devices/system/cpu/cpu$T1/thermal_throttle/core_throttle_total_time_ms) )); }
temp() { night_temp_c || echo 0; }   # by thermal-zone TYPE (night_lib.sh)
perm() { local a=$1 k=$2 s r; s=$(( (k / 2) % ${#a} )); r="${a:s}${a:0:s}"; [ $((k % 2)) = 1 ] && r=$(printf '%s' "$r" | rev); echo "$r"; }
timed_done() { local k=$1 a; for a in A B Z; do [ -s "$D/rc.$a.$k.txt" ] && [ -s "$D/rc.$a.$k.meta" ] || return 1; done; }
drop_unit() { local k=$1 a; for a in A B Z; do rm -f "${D:?}/rc.$a.$k.txt" "${D:?}/rc.$a.$k.meta"; done; }
sweep() { local f p k; for f in "$D"/*.txt "$D"/*.meta; do [ -e "$f" ] || continue; p=$(basename "${f%.*}"); k=${p##*.}
  timed_done "$k" || { echo "$(date +%T) round $k incomplete from an earlier start: deleted"; drop_unit "$k"; }; done; }
last_round() { local f k m=-1 p; for f in "$D"/*.meta; do [ -e "$f" ] || continue; p=$(basename "${f%.meta}"); k=${p##*.}; [ "$k" -gt "$m" ] && m=$k; done; echo "$m"; }
analyse() { # ab.py figures, ab-score.md, ab.txt, weak.txt; under the lock when it is free (the queue may be timing), at low priority
  if night_take; then nice -n 19 python3 -I "$H/score.py" "$O" > "$O/score.out" 2>&1; SCORE_RC=$?; night_release; else nice -n 19 python3 -I "$H/score.py" "$O" > "$O/score.out" 2>&1; SCORE_RC=$?; fi; }
FAILS=0; SCORE_RC=0
timed() { # arm k: 0 done, 1 night_arm_gate gave up (drop the unit); exits 1 after three runs in a row without CHECK ok
  local arm=$1 k=$2 f=$D/rc.$1.$2 t0 p0 m0
  [ -s "$f.txt" ] && [ -s "$f.meta" ] && return 0
  night_arm_gate || return 1
  p0=$(temp); m0=$(thr); t0=$(date +%s.%N)
  RAW="$f.raw" "$H/run_one2.sh" "$arm" > "$f.txt" 2>&1
  echo "{\"t0\": $t0, \"t1\": $(date +%s.%N), \"pkg_c\": $p0, \"throttle_ms\": $(( $(thr) - m0 ))}" > "$f.meta"
  if grep -a -q "^CHECK ok readcost" "$f.txt" && grep -a -q "^CHECK ok savecost" "$f.txt"; then FAILS=0; else FAILS=$((FAILS + 1)); echo "$(date +%T) $arm round $k: no CHECK ok ($FAILS in a row; see $f.txt)"; fi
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
  if [ "$k" = 0 ]; then for a in A B Z; do { grep -a -q "^CHECK ok readcost" "$D/rc.$a.0.txt" && grep -a -q "^CHECK ok savecost" "$D/rc.$a.0.txt"; } || { echo "$(date +%T) round 0 failed its checks (arm $a)"; exit 2; }; done; fi; }
sweep
for k in $(seq 0 "$N"); do round "$k"; done
while :; do
  analyse; [ $SCORE_RC = 0 ] && break
  [ $SCORE_RC = 3 ] || { echo "score.py failed (rc $SCORE_RC): see $O/score.out"; exit 1; }
  a=$(last_round); [ "$a" -ge "$MAX" ] && break
  for k in $((a + 1)) $((a + 2)); do [ "$k" -le "$MAX" ] && round "$k"; done
done
echo "rounds 0..$(last_round); weak list ($O/weak.txt):"; cat "$O/weak.txt"; grep -E "^==|clean pairs|VERDICT|median" "$O/ab.txt"; echo ALLDONE
