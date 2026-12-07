#!/usr/bin/env bash
# REMOVE WHEN: the native-colres-ab-laptop study (README in this folder) is finished and PR humemai/arcadedb-embedded-python#526 is merged or closed.
# run_ab.sh (timed): ONE image (PR #526's columnar result frames, env.sh), three arms that differ only by the environment variable ARCADEDB_NATIVE_COLRES: A = 0 (JSON text with #521's float32 tail), B = unset (frames, minimum 16 rows), Z = 0 again (the A/A control).
# One run = one fresh process of cr_ab.py over a fresh copy of the database template. Ratios B/A (< 1 = the frames are faster) and Z/A (the control). The rule is in README.md and is implemented by score.py.
# One ROUND = the three arms under ONE hold of the shared timed lock (night_lib.sh night_take/night_release). night_arm_gate (DECISIONS #214) runs before every timed arm: night_gate, then the arms after the first wait until the package is
# within 2 C of the first arm's start temperature (at most NIGHT_COOL_CAP_S, default 120 s). Arm order inside a round: ABZ rotated by (k/2) places and REVERSED on odd rounds, so every pair is in both orders in each block of two rounds (ABBA);
# round 0 is dropped by ab.py (warm-up). The database copy (untimed) is made after the gate and before the run's t0.
# Each run's .meta: t0, t1, pkg_c, throttle_ms (core_throttle_total_time_ms summed over the 2 timed cores), ncores (2: what throttle_ms sums, as tools/ab.py's per-core THROTTLE RULE expects), own_pids (none: no server container here).
# Stop rule (score.py): rounds 0..NROUNDS (default 12), then +2 rounds until every figure has >= 10 clean pairs (B/A and Z/A) and the B/A intervals are no wider than 0.10, at most round MAXR (default 30).
# Deadline: no round starts after $NIGHT_DEADLINE (the queue's; by hand without one: now + 12 h); a round that cannot finish by DEADLINE + 30 min (night_arm_gate gave up) is deleted whole and the script exits 75; at every start a round with
# only some of its runs finished (e.g. after a SIGTERM) is deleted too. Finished rounds are skipped, so the study resumes over several nights.
# Exit 0 = ALLDONE (ab-score.md says whether it is weak at the cap), 75 = paused, 1 also when the decoded rows differ between runs (score.py exit 4, any digest mismatch stops the study), 1 = refused (a pinned input changed) or the runs fail (3 in a row without CHECK ok) or score.py crashed, 2 = round 0 failed its checks.
# Env: OUT (default ab, relative to this folder), NROUNDS, MAXR (a given NROUNDS also caps the top-up unless MAXR is given: dry runs), CPUS (default 6,7; dry runs 14,15), NIGHT_DRY=1 (no gates, no cool-down), NIGHT_LOCK (dry runs: a throwaway), SCALE (dry runs: iteration counts).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1; . "$H/../laptop-night-queue-20261022/night_lib.sh"
export NIGHT_DEADLINE=${NIGHT_DEADLINE:-$(( $(date +%s) + 43200 ))}
N=${NROUNDS:-12}; MAX=${MAXR:-${NROUNDS:-30}}; [ "$MAX" -lt "$N" ] && MAX=$N
CPUS=${CPUS:-6,7}; T0=${CPUS%,*}; T1=${CPUS#*,}; NC=2; export CPUS; export CS_FROM_RUN_AB=1   # run_one.sh refuses cores 6,7 without it
O=${OUT:-ab}; case $O in /*) ;; *) O=$H/$O;; esac; mkdir -p "$O" "$WORK"
nice -n 19 bash "$H/prep.sh" || exit 1
( cd "$H" && nice -n 19 sha256sum -c --quiet SHA256SUMS ) || { echo "pinned file changed: stop"; exit 1; }
printf 'image %s (sha256 %s, jvector %s)\npython tree %s (%s)\ndatabase template %s (%s)\nisolate args %s\narms: A ARCADEDB_NATIVE_COLRES=0 (JSON text), B unset (frames, min 16), Z ARCADEDB_NATIVE_COLRES=0 again (A/A)\npython %s, numpy %s, jpype1 %s (import only)\ncpus %s; %s; %s; rounds %s cap %s; deadline %s; started %s\n' \
  "$LIB" "$LIB_SHA" "$JV_SHA" "$TREE" "$TREE_SHA" "$TEMPLATE" "$TEMPLATE_SHA" "$ISOLATE_ARGS" "$PYV" "$NP" "$JP" "$CPUS" "$(uname -r)" "$(grep -m1 'model name' /proc/cpuinfo)" "$N" "$MAX" "$(date -d @"$NIGHT_DEADLINE" '+%F %T')" "$(date '+%F %T')" > "$O/arms.txt"
cat "$H/SHA256SUMS" >> "$O/arms.txt"
thr() { echo $(( $(cat /sys/devices/system/cpu/cpu$T0/thermal_throttle/core_throttle_total_time_ms) + $(cat /sys/devices/system/cpu/cpu$T1/thermal_throttle/core_throttle_total_time_ms) )); }
temp() { night_temp_c || echo 0; }   # by thermal-zone TYPE (night_lib.sh)
perm() { local a=ABZ k=$1 s r; s=$(( (k / 2) % ${#a} )); r="${a:s}${a:0:s}"; [ $((k % 2)) = 1 ] && r=$(printf '%s' "$r" | rev); echo "$r"; }
round_done() { local a; for a in A B Z; do [ -s "$O/$a.$1.txt" ] && [ -s "$O/$a.$1.meta" ] || return 1; done; }
drop_round() { local a; for a in A B Z; do rm -f "${O:?}/$a.$1.txt" "${O:?}/$a.$1.meta"; done; }
sweep() { local f p k; for f in "$O"/[ABZ].*.txt "$O"/[ABZ].*.meta; do [ -e "$f" ] || continue; p=$(basename "${f%.*}"); k=${p##*.}
  round_done "$k" || { echo "$(date +%T) round $k incomplete from an earlier start: deleted"; drop_round "$k"; }; done; }
last_round() { local f k m=-1 p; for f in "$O"/[ABZ].*.meta; do [ -e "$f" ] || continue; p=$(basename "${f%.meta}"); k=${p##*.}; [ "$k" -gt "$m" ] && m=$k; done; echo "$m"; }
analyse() { # ab.py figures, ab-score.md, ab.txt, weak.txt; under the lock when it is free (the queue may be timing), at low priority; SCORE_FINAL=1 at the round cap
  local fin=0; [ "$(last_round)" -ge "$MAX" ] && fin=1; export SCORE_FINAL=$fin
  if night_take; then nice -n 19 python3 -I "$H/score.py" "$O" > "$O/score.out" 2>&1; SCORE_RC=$?; night_release; else nice -n 19 python3 -I "$H/score.py" "$O" > "$O/score.out" 2>&1; SCORE_RC=$?; fi; }
FAILS=0; SCORE_RC=0
timed() { # arm k: 0 done, 1 night_arm_gate gave up (drop the round); exits 1 after three runs in a row without CHECK ok
  local arm=$1 k=$2 f=$O/$1.$2 t0 p0 m0 db=$WORK/db.$1.$$
  [ -s "$f.txt" ] && [ -s "$f.meta" ] && return 0
  night_arm_gate || return 1
  rm -rf "$db"; taskset -c "$CPUS" nice -n 0 cp -r "$TEMPLATE" "$db" || { echo "cannot copy the template"; night_release; exit 1; }   # untimed, before t0
  p0=$(temp); m0=$(thr); t0=$(date +%s.%N)
  DB_PATH=$db "$H/run_one.sh" "$arm" > "$f.txt" 2>&1
  echo "{\"t0\": $t0, \"t1\": $(date +%s.%N), \"pkg_c\": $p0, \"throttle_ms\": $(( $(thr) - m0 )), \"ncores\": $NC, \"own_pids\": []}" > "$f.meta"; rm -rf "$db"
  if grep -a -q "^CHECK ok cr" "$f.txt"; then FAILS=0; else FAILS=$((FAILS + 1)); echo "$(date +%T) $arm round $k: no CHECK ok ($FAILS in a row; see $f.txt)"; fi
  echo "$(date +%T) $arm round $k done"
  if grep -a -q "^CHECK FAILED cr.*digest" "$f.txt"; then echo "$(date +%T) $arm round $k: the decoded rows differ from the pinned digests: STOP (see $f.txt)"; night_release; exit 1; fi
  [ "$FAILS" -ge 3 ] && { echo "3 runs in a row without CHECK ok: stop; outputs in $O"; night_release; exit 1; }
  return 0; }
round() { # k
  local k=$1 a
  round_done "$k" && return 0
  night_take || { echo "$(date +%T) deadline: round $k not started"; analyse; exit 75; }
  for a in $(perm "$k" | grep -o .); do
    timed "$a" "$k" || { night_release; drop_round "$k"; echo "$(date +%T) round $k dropped (deadline + 30 min)"; analyse; exit 75; }
  done
  night_release
  if [ "$k" = 0 ]; then for a in A B Z; do grep -a -q "^CHECK ok cr" "$O/$a.0.txt" || { echo "$(date +%T) round 0 failed its checks (arm $a)"; exit 2; }; done; fi; }
sweep
for k in $(seq 0 "$N"); do round "$k"; done
while :; do
  analyse; [ $SCORE_RC = 0 ] && break
  [ $SCORE_RC = 4 ] && { echo "the decoded rows differ between runs: STOP (see $O/ab-score.md)"; exit 1; }
  [ $SCORE_RC = 3 ] || { echo "score.py failed (rc $SCORE_RC): see $O/score.out"; exit 1; }
  a=$(last_round); [ "$a" -ge "$MAX" ] && break
  for k in $((a + 1)) $((a + 2)); do [ "$k" -le "$MAX" ] && round "$k"; done
done
echo "rounds 0..$(last_round); weak list ($O/weak.txt) and wide list ($O/wide.txt):"; cat "$O/weak.txt" "$O/wide.txt" 2> /dev/null; grep -E "^==|clean pairs|VERDICT|median" "$O/ab.txt"; tail -n 3 "$O/ab-score.md"; echo ALLDONE
