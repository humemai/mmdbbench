#!/usr/bin/env bash
# REMOVE WHEN: the concurrency-oltp-ab-laptop study (README in this folder) is finished and its verdict is folded into the which-package table.
# run_ab.sh (timed): native wheel `arcadedb` (A, and Z = the A/A control) against the JVM wheel `arcadedb-jvm` (B), both pinned (env.sh), on the concurrent and OLTP workloads of conc_ab.py: oltp1, mixed_r1, mixed_r2, mixed_r4,
# writers_w1, writers_w2, writers_w4. Ratio printed by score.py = native / JVM per figure (< 1 = native better); throughput is inverted first (README.md: the rule).
# One UNIT = one workload of one round, all its arms (A B Z), under ONE hold of the shared timed lock (night_lib.sh night_take/night_release). night_arm_gate (night_lib.sh, DECISIONS #214) runs before every timed arm: night_gate, then
# the arms after the first wait until the package is within 2 C of the first arm's start temperature (at most NIGHT_COOL_CAP_S, default 120 s); pkg_c is read right after it. Arm order inside a unit: the arm string rotated by (k/2) positions
# and REVERSED on odd rounds, so every pair of arms is in both orders in each block of two rounds (ABBA); round 0 is dropped by ab.py (warm-up).
# Stop rule (score.py): rounds 0..NROUNDS (default 12), then +2 rounds until every gating figure has >= 10 clean pairs and a 95% CI width <= 0.10 and its A/A is clean, at most round MAXR (default 30).
# Deadline: no unit starts after $NIGHT_DEADLINE (the queue's; by hand without one: now + 12 h); a unit that cannot finish by DEADLINE + 30 min (night_arm_gate gave up) is deleted whole and the script exits 75; at every start a unit with
# only some of its timed runs finished (e.g. after a SIGTERM) is deleted too. Finished units are skipped, so the study resumes over several nights.
# Exit 0 = ALLDONE (ab-score.md says whether it is weak at the cap), 75 = paused, 1 = refused (a pinned file, a tree or the OUT directory's wheels changed), the workloads fail (3 runs in a row without CHECK ok) or score.py crashed.
# Env: OUT (default ab, relative to this folder), NROUNDS, MAXR (a given NROUNDS also caps the top-up unless MAXR is given: dry runs), WLS (default all seven; a rerun of only the weak workloads), CPUS (default 6,7; dry runs 14,15),
# NIGHT_DRY=1 (no gates, no cool-down), NIGHT_LOCK (dry runs: a throwaway), CO_NV / CO_NE / CO_OLTP_N / CO_WARM / CO_WINDOW / CO_WWINDOW (dry runs: smaller shapes; passed on by run_one.sh).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1; . "$H/../laptop-night-queue-20261022/night_lib.sh"
export NIGHT_DEADLINE=${NIGHT_DEADLINE:-$(( $(date +%s) + 43200 ))}
N=${NROUNDS:-12}; MAX=${MAXR:-${NROUNDS:-30}}; [ "$MAX" -lt "$N" ] && MAX=$N
WLS=${WLS:-oltp1 mixed_r1 mixed_r2 mixed_r4 writers_w1 writers_w2 writers_w4}
CPUS=${CPUS:-6,7}; T0=${CPUS%,*}; T1=${CPUS#*,}; export CPUS; export CS_FROM_RUN_AB=1   # run_one.sh refuses cores 6,7 without it
O=${OUT:-ab}; case $O in /*) ;; *) O=$H/$O;; esac; D=$O/ab; mkdir -p "$D" "$WORK"
ID="native $SHA_NATIVE jvm $SHA_JVM"
if [ -s "$O/wheel.txt" ] && [ "$(cat "$O/wheel.txt")" != "$ID" ]; then echo "$O was started on '$(cat "$O/wheel.txt")', now '$ID': stop (use another OUT)"; exit 1; fi
nice -n 19 bash "$H/prep.sh" || exit 1
( cd "$H" && nice -n 19 sha256sum -c --quiet SHA256SUMS ) || { echo "pinned file changed: stop"; exit 1; }
echo "$ID" > "$O/wheel.txt"
printf 'A = native wheel %s (dist arcadedb) sha256 %s tree %s\nB = JVM wheel %s (dist arcadedb-jvm) sha256 %s tree %s\nZ = native again (A/A control)\nheaps: %s\nworkloads: %s; arms A B Z; python %s, numpy %s, JPype1 %s (B only)\ncpus %s; %s; %s; rounds %s cap %s; deadline %s; started %s\n' \
  "$WHEEL_NATIVE" "$SHA_NATIVE" "$TREE_SHA_NATIVE" "$WHEEL_JVM" "$SHA_JVM" "$TREE_SHA_JVM" "$HEAP_NOTE" "$WLS" "$PYV" "$NP" "$JP" "$CPUS" "$(uname -r)" "$(grep -m1 'model name' /proc/cpuinfo)" "$N" "$MAX" "$(date -d @"$NIGHT_DEADLINE" '+%F %T')" "$(date '+%F %T')" > "$O/arms.txt"
cat "$H/SHA256SUMS" >> "$O/arms.txt"
thr() { echo $(( $(cat /sys/devices/system/cpu/cpu$T0/thermal_throttle/core_throttle_total_time_ms) + $(cat /sys/devices/system/cpu/cpu$T1/thermal_throttle/core_throttle_total_time_ms) )); }
temp() { night_temp_c || echo 0; }   # by thermal-zone TYPE (night_lib.sh)
ARMS=ABZ
perm() { local a=$1 k=$2 s r; s=$(( (k / 2) % ${#a} )); r="${a:s}${a:0:s}"; [ $((k % 2)) = 1 ] && r=$(printf '%s' "$r" | rev); echo "$r"; }
timed_done() { local wl=$1 k=$2 a n=0 t=0; for a in $(echo $ARMS | grep -o .); do t=$((t + 1)); [ -s "$D/$wl.$a.$k.txt" ] && [ -s "$D/$wl.$a.$k.meta" ] && n=$((n + 1)); done; [ "$n" = "$t" ]; }
drop_unit() { local wl=$1 k=$2 a; for a in $(echo $ARMS | grep -o .); do rm -f "${D:?}/$wl.$a.$k.txt" "${D:?}/$wl.$a.$k.meta"; done; }
sweep() { local f p wl k; for f in "$D"/*.txt "$D"/*.meta; do [ -e "$f" ] || continue; p=$(basename "${f%.*}"); wl=${p%%.*}; k=${p##*.}
  timed_done "$wl" "$k" || { echo "$(date +%T) unit $wl round $k incomplete from an earlier start: deleted"; drop_unit "$wl" "$k"; }; done; }
last_round() { local f k m=-1 p; for f in "$D"/*.meta; do [ -e "$f" ] || continue; p=$(basename "${f%.meta}"); k=${p##*.}; [ "$k" -gt "$m" ] && m=$k; done; echo "$m"; }
analyse() { # ab.py figures, ab-score.md, ab.txt, weak.txt; under the lock when it is free (the queue may be timing), at low priority
  if night_take; then nice -n 19 python3 -I "$H/score.py" "$O" > "$O/score.out" 2>&1; SCORE_RC=$?; night_release; else nice -n 19 python3 -I "$H/score.py" "$O" > "$O/score.out" 2>&1; SCORE_RC=$?; fi; }
FAILS=0; SCORE_RC=0
timed() { # wl arm k: 0 done, 1 night_arm_gate gave up (drop the unit); exits 1 after three runs in a row without CHECK ok
  local wl=$1 arm=$2 k=$3 f=$D/$1.$2.$3 t0 p0 m0
  [ -s "$f.txt" ] && [ -s "$f.meta" ] && return 0
  night_arm_gate || return 1
  p0=$(temp); m0=$(thr); t0=$(date +%s.%N)
  "$H/run_one.sh" "$arm" "$wl" > "$f.txt" 2>&1
  echo "{\"t0\": $t0, \"t1\": $(date +%s.%N), \"pkg_c\": $p0, \"throttle_ms\": $(( $(thr) - m0 ))}" > "$f.meta"
  if grep -a -q "^CHECK ok $wl" "$f.txt"; then FAILS=0; else FAILS=$((FAILS + 1)); echo "$(date +%T) $wl $arm round $k: no CHECK ok ($FAILS in a row; see $f.txt)"; fi
  echo "$(date +%T) $wl $arm round $k done"
  [ "$FAILS" -ge 3 ] && { echo "3 runs in a row without CHECK ok: stop; outputs in $D"; night_release; exit 1; }
  return 0; }
unit() { # wl k
  local wl=$1 k=$2 a
  timed_done "$wl" "$k" && return 0
  night_take || { echo "$(date +%T) deadline: $wl round $k not started"; analyse; exit 75; }
  for a in $(perm "$ARMS" "$k" | grep -o .); do
    timed "$wl" "$a" "$k" || { night_release; drop_unit "$wl" "$k"; echo "$(date +%T) $wl round $k dropped (deadline + 30 min)"; analyse; exit 75; }
  done
  night_release
  if [ "$k" = 0 ]; then for a in $(echo $ARMS | grep -o .); do grep -a -q "^CHECK ok $wl" "$D/$wl.$a.0.txt" || { echo "$(date +%T) round 0 failed its checks ($wl $a)"; exit 2; }; done; fi; }
round() { local w; for w in $WLS; do unit "$w" "$1"; done; }
sweep
for k in $(seq 0 "$N"); do round "$k"; done
while :; do
  analyse; [ $SCORE_RC = 0 ] && break
  [ $SCORE_RC = 3 ] || { echo "score.py failed (rc $SCORE_RC): see $O/score.out"; exit 1; }
  a=$(last_round); [ "$a" -ge "$MAX" ] && break
  for k in $((a + 1)) $((a + 2)); do [ "$k" -le "$MAX" ] && round "$k"; done
done
echo "rounds 0..$(last_round); weak list ($O/weak.txt):"; cat "$O/weak.txt"; grep -E "^==|clean pairs|VERDICT|median" "$O/ab.txt"; echo ALLDONE
