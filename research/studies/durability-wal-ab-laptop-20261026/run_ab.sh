#!/usr/bin/env bash
# REMOVE WHEN: the durability-wal-ab-laptop study (README in this folder) is finished and its verdict is folded into the docs durability tips (backlog D-03) and the OLTP default question.
# run_ab.sh (timed): durability and page-cache SETTINGS inside each wheel, native wheel `arcadedb` and JVM wheel `arcadedb-jvm`, both pinned (env.sh), scored separately. UNITS (one workload on one wheel): oltp-native, oltp-jvm (arms A B C E Z),
# bulk-native, bulk-jvm (arms A B C D E F Z). A default, B WAL off, C db.set_wal_flush('yes_full'), D maxPageRAM 8192 MB, E db.set_wal_flush('yes_nometadata'), F maxPageRAM 128 MB, Z = A again (A/A control); env.sh has the arm table.
# Ratios printed by score.py = arm / A per figure (< 1 = the arm is faster or smaller); throughput is inverted first (README.md: the rule).
# One UNIT of one round = all its arms under ONE hold of the shared timed lock (night_lib.sh night_take/night_release). night_arm_gate (night_lib.sh, DECISIONS #214) runs before every timed arm: night_gate, then the arms after the first
# wait until the package is within 2 C of the first arm's start temperature (at most NIGHT_COOL_CAP_S, default 120 s); pkg_c is read right after it. Arm order inside a unit: the arm string rotated by (k/2) positions and REVERSED on odd rounds,
# so every pair of arms is in both orders in each block of two rounds (ABBA); round 0 is dropped by ab.py (warm-up).
# Stop rule (score.py): rounds 0..NROUNDS (default 12), then +2 rounds until every gating figure is complete (>= 10 clean pairs, a decided or narrow CI, a clean A/A), at most round MAXR (default 30).
# Deadline: no unit starts after $NIGHT_DEADLINE (the queue's; by hand without one: now + 12 h); a unit that cannot finish by DEADLINE + 30 min (night_arm_gate gave up) is deleted whole and the script exits 75; at every start a unit with
# only some of its timed runs finished (e.g. after a SIGTERM) is deleted too. Finished units are skipped, so the study resumes over several nights.
# Exit 0 = ALLDONE (ab-score.md says whether it is weak at the cap), 75 = paused, 1 = refused (a pinned file, a tree or the OUT directory's wheels changed), the workloads fail (3 runs in a row without CHECK ok) or score.py crashed.
# Env: OUT (default ab, relative to this folder), NROUNDS, MAXR (a given NROUNDS also caps the top-up unless MAXR is given: dry runs), UNITS (default all four; a rerun of only the weak units), CPUS (default 6,7; dry runs 14,15),
# NIGHT_DRY=1 (no gates, no cool-down), NIGHT_LOCK (dry runs: a throwaway), DUR_TX / DUR_ACCTS / DUR_DOCS_N (dry runs: smaller shapes; passed on by run_one.sh).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1; . "$H/../laptop-night-queue-20261022/night_lib.sh"
export NIGHT_DEADLINE=${NIGHT_DEADLINE:-$(( $(date +%s) + 43200 ))}
N=${NROUNDS:-12}; MAX=${MAXR:-${NROUNDS:-30}}; [ "$MAX" -lt "$N" ] && MAX=$N
UNITS=${UNITS:-oltp-native oltp-jvm bulk-native bulk-jvm}
CPUS=${CPUS:-6,7}; T0=${CPUS%,*}; T1=${CPUS#*,}; export CPUS; export CS_FROM_RUN_AB=1   # run_one.sh refuses cores 6,7 without it
O=${OUT:-ab}; case $O in /*) ;; *) O=$H/$O;; esac; D=$O/ab; mkdir -p "$D" "$WORK"
ID="native $SHA_NATIVE jvm $SHA_JVM"
if [ -s "$O/wheel.txt" ] && [ "$(cat "$O/wheel.txt")" != "$ID" ]; then echo "$O was started on '$(cat "$O/wheel.txt")', now '$ID': stop (use another OUT)"; exit 1; fi
nice -n 19 bash "$H/prep.sh" || exit 1
( cd "$H" && nice -n 19 sha256sum -c --quiet SHA256SUMS ) || { echo "pinned file changed: stop"; exit 1; }
echo "$ID" > "$O/wheel.txt"
printf 'native wheel %s (dist arcadedb) sha256 %s tree %s\nJVM wheel %s (dist arcadedb-jvm) sha256 %s tree %s\narms: A default, B WAL off (-Darcadedb.txWAL=false), C set_wal_flush yes_full, D maxPageRAM %s MB (bulk), E set_wal_flush yes_nometadata, F maxPageRAM %s MB (bulk), Z = A again (A/A)\nheaps: %s\nunits: %s; python %s, numpy %s, JPype1 %s (JVM only)\ncpus %s; %s; %s; rounds %s cap %s; deadline %s; started %s\n' \
  "$WHEEL_NATIVE" "$SHA_NATIVE" "$TREE_SHA_NATIVE" "$WHEEL_JVM" "$SHA_JVM" "$TREE_SHA_JVM" "$PAGE_BIG_MB" "$PAGE_SMALL_MB" "$HEAP_NOTE" "$UNITS" "$PYV" "$NP" "$JP" "$CPUS" "$(uname -r)" "$(grep -m1 'model name' /proc/cpuinfo)" "$N" "$MAX" "$(date -d @"$NIGHT_DEADLINE" '+%F %T')" "$(date '+%F %T')" > "$O/arms.txt"
cat "$H/SHA256SUMS" >> "$O/arms.txt"
thr() { echo $(( $(cat /sys/devices/system/cpu/cpu$T0/thermal_throttle/core_throttle_total_time_ms) + $(cat /sys/devices/system/cpu/cpu$T1/thermal_throttle/core_throttle_total_time_ms) )); }
temp() { night_temp_c || echo 0; }   # by thermal-zone TYPE (night_lib.sh)
arms_of() { case $1 in oltp-*) echo ABCEZ;; bulk-*) echo ABCDEFZ;; esac; }
perm() { local a=$1 k=$2 s r; s=$(( (k / 2) % ${#a} )); r="${a:s}${a:0:s}"; [ $((k % 2)) = 1 ] && r=$(printf '%s' "$r" | rev); echo "$r"; }
timed_done() { local u=$1 k=$2 a n=0 t=0; for a in $(arms_of "$u" | grep -o .); do t=$((t + 1)); [ -s "$D/$u.$a.$k.txt" ] && [ -s "$D/$u.$a.$k.meta" ] && n=$((n + 1)); done; [ "$n" = "$t" ]; }
drop_unit() { local u=$1 k=$2 a; for a in $(arms_of "$u" | grep -o .); do rm -f "${D:?}/$u.$a.$k.txt" "${D:?}/$u.$a.$k.meta"; done; }
sweep() { local f p u k; for f in "$D"/*.txt "$D"/*.meta; do [ -e "$f" ] || continue; p=$(basename "${f%.*}"); u=${p%%.*}; k=${p##*.}
  timed_done "$u" "$k" || { echo "$(date +%T) unit $u round $k incomplete from an earlier start: deleted"; drop_unit "$u" "$k"; }; done; }
last_round() { local f k m=-1 p; for f in "$D"/*.meta; do [ -e "$f" ] || continue; p=$(basename "${f%.meta}"); k=${p##*.}; [ "$k" -gt "$m" ] && m=$k; done; echo "$m"; }
analyse() { # ab.py figures, ab-score.md, ab.txt, weak.txt; under the lock when it is free (the queue may be timing), at low priority
  if night_take; then nice -n 19 python3 -I "$H/score.py" "$O" > "$O/score.out" 2>&1; SCORE_RC=$?; night_release; else nice -n 19 python3 -I "$H/score.py" "$O" > "$O/score.out" 2>&1; SCORE_RC=$?; fi; }
FAILS=0; SCORE_RC=0
timed() { # unit arm k: 0 done, 1 night_arm_gate gave up (drop the unit); exits 1 after three runs in a row without CHECK ok
  local u=$1 arm=$2 k=$3 f=$D/$1.$2.$3 t0 p0 m0
  [ -s "$f.txt" ] && [ -s "$f.meta" ] && return 0
  night_arm_gate || return 1
  p0=$(temp); m0=$(thr); t0=$(date +%s.%N)
  "$H/run_one.sh" "$arm" "$u" > "$f.txt" 2>&1
  echo "{\"t0\": $t0, \"t1\": $(date +%s.%N), \"pkg_c\": $p0, \"throttle_ms\": $(( $(thr) - m0 ))}" > "$f.meta"
  if grep -a -q "^CHECK ok ${u%%-*}" "$f.txt"; then FAILS=0; else FAILS=$((FAILS + 1)); echo "$(date +%T) $u $arm round $k: no CHECK ok ($FAILS in a row; see $f.txt)"; fi
  echo "$(date +%T) $u $arm round $k done"
  [ "$FAILS" -ge 3 ] && { echo "3 runs in a row without CHECK ok: stop; outputs in $D"; night_release; exit 1; }
  return 0; }
unit() { # unit k
  local u=$1 k=$2 a
  timed_done "$u" "$k" && return 0
  night_take || { echo "$(date +%T) deadline: $u round $k not started"; analyse; exit 75; }
  for a in $(perm "$(arms_of "$u")" "$k" | grep -o .); do
    timed "$u" "$a" "$k" || { night_release; drop_unit "$u" "$k"; echo "$(date +%T) $u round $k dropped (deadline + 30 min)"; analyse; exit 75; }
  done
  night_release
  if [ "$k" = 0 ]; then for a in $(arms_of "$u" | grep -o .); do grep -a -q "^CHECK ok ${u%%-*}" "$D/$u.$a.0.txt" || { echo "$(date +%T) round 0 failed its checks ($u $a)"; exit 2; }; done; fi; }
round() { local u; for u in $UNITS; do unit "$u" "$1"; done; }
sweep
for k in $(seq 0 "$N"); do round "$k"; done
while :; do
  analyse; [ $SCORE_RC = 0 ] && break
  [ $SCORE_RC = 3 ] || { echo "score.py failed (rc $SCORE_RC): see $O/score.out"; exit 1; }
  a=$(last_round); [ "$a" -ge "$MAX" ] && break
  for k in $((a + 1)) $((a + 2)); do [ "$k" -le "$MAX" ] && round "$k"; done
done
echo "rounds 0..$(last_round); weak list ($O/weak.txt):"; cat "$O/weak.txt"; grep -E "^==|clean pairs|VERDICT|median" "$O/ab.txt"; echo ALLDONE
