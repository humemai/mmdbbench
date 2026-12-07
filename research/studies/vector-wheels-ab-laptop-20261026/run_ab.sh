#!/usr/bin/env bash
# REMOVE WHEN: the vector-wheels-ab-laptop study (README in this folder) is finished and its verdicts are folded into the vector rows of the `which-package` docs page (ArcadeData/arcadedb-python), BACKLOG-bindings A-06 and the #10704 beam-default discussion.
# run_ab.sh (timed): the two shipped merged wheels against each other on VECTOR workloads (vec.py). A = native `arcadedb` (default provider, the reference), B = `arcadedb-jvm`, Z = native again (A/A control), H = native with ARCADEDB_VECTOR_PROVIDER=native (jvector Highway; amendment 2026-10-30); all import as `arcadedb`; JVM heap = the wheel default, native = the equal explicit -Xmx (env.sh).
# Units (vec.py, README): vec128 vec768 vec1536 (100k x 128/768/1536-d; vec128m, 1M x 128-d, dropped 2026-10-30). UNITS=<comma list> runs a subset (queue lines cannot pass it: edit UNITS_ALL in env.sh instead); the subset is written to $OUT/units.txt and may not change in an OUT.
# One UNIT = one workload unit of one round, all its arms (4 runs), under ONE hold of the shared timed lock (night_lib.sh night_take/night_release). night_arm_gate (night_lib.sh, DECISIONS #214) runs before every timed arm: night_gate, then
# the arms after the first wait until the package is within 2 C of the first arm's start temperature (at most NIGHT_COOL_CAP_S, default 120 s); pkg_c is read right after it. Arm order inside a unit: the arm string ABZH rotated by (k/2)
# positions and REVERSED on odd rounds, so every pair of arms is in both orders in each block of two rounds (ABBA); round 0 is dropped by ab.py (warm-up). Units run in the order of UNITS_ALL inside a round.
# Stop rule (score.py): rounds 0..NROUNDS (default 12), then +2 rounds until every gating figure has >= 10 clean pairs and a relative 95% CI width <= 0.10 and the A/A rule holds, at most round MAXR (default 20).
# Deadline: no unit starts after $NIGHT_DEADLINE (the queue's; by hand without one: now + 12 h); a unit that cannot finish by DEADLINE + 30 min (night_arm_gate gave up) is deleted whole and the script exits 75; at every start a unit with
# only some of its timed runs finished (e.g. after a SIGTERM) is deleted too. Finished units are skipped, so the study resumes over several nights.
# Exit 0 = ALLDONE (ab-score.md says whether it is weak at the cap), 75 = paused, 1 = refused (a pinned file, a tree, the unit list or the OUT directory's wheels changed), the workloads fail (3 runs in a row without CHECK ok) or score.py crashed.
# Env: OUT (default ab, relative to this folder), UNITS, NROUNDS, MAXR (a given NROUNDS also caps the top-up unless MAXR is given: dry runs), CPUS (default 6,7; dry runs 14,15), SCALE (dry runs: divides every size), NICE no,
# NIGHT_DRY=1 (no gates, no cool-down), NIGHT_LOCK (dry runs: a throwaway).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1; . "$H/../laptop-night-queue-20261022/night_lib.sh"
export NIGHT_DEADLINE=${NIGHT_DEADLINE:-$(( $(date +%s) + 43200 ))}
N=${NROUNDS:-12}; MAX=${MAXR:-${NROUNDS:-20}}; [ "$MAX" -lt "$N" ] && MAX=$N
CPUS=${CPUS:-6,7}; T0=${CPUS%,*}; T1=${CPUS#*,}; export CPUS; export CS_FROM_RUN_AB=1   # run_one.sh refuses cores 6,7 without it
UL=${UNITS:-$UNITS_ALL}; UL=${UL//,/ }
for u in $UL; do case " $UNITS_ALL " in *" $u "*) ;; *) echo "unknown unit '$u' (known: $UNITS_ALL)"; exit 1;; esac; done
UL=$(for u in $UNITS_ALL; do case " $UL " in *" $u "*) echo "$u";; esac; done | tr '\n' ' '); UL=${UL% }   # canonical order
O=${OUT:-ab}; case $O in /*) ;; *) O=$H/$O;; esac; D=$O/ab; mkdir -p "$D" "$WORK"
if [ -s "$O/wheel.txt" ] && [ "$(cat "$O/wheel.txt")" != "$WHEEL_ID" ]; then echo "$O was started on '$(cat "$O/wheel.txt")', now '$WHEEL_ID': stop (use another OUT)"; exit 1; fi
if [ -s "$O/units.txt" ] && [ "$(cat "$O/units.txt")" != "$UL" ]; then echo "$O was started with units '$(cat "$O/units.txt")', now '$UL': stop (use another OUT)"; exit 1; fi
nice -n 19 bash "$H/prep.sh" || exit 1
( cd "$H" && nice -n 19 sha256sum -c --quiet SHA256SUMS ) || { echo "pinned file changed: stop"; exit 1; }
echo "$WHEEL_ID" > "$O/wheel.txt"; echo "$UL" > "$O/units.txt"
printf 'arms: A native (arcadedb, default provider), B JVM (arcadedb-jvm), Z native again (A/A), H native with ARCADEDB_VECTOR_PROVIDER=native (Highway); released pair, bindings 2f28a328be, engine a3a5d12457\nnative sha256 %s, tree %s\njvm sha256 %s, tree %s\nheap: %s\npython %s, numpy %s, JPype1 %s (JVM arm only)\nunits: %s\ncpus %s; %s; %s; rounds %s cap %s; deadline %s; started %s\n' \
  "$NAT_SHA" "$NAT_TREE_SHA" "$JVM_SHA" "$JVM_TREE_SHA" "$HEAP_NOTE" "$PYV" "$NP" "$JP" "$UL" "$CPUS" "$(uname -r)" "$(grep -m1 'model name' /proc/cpuinfo)" "$N" "$MAX" "$(date -d @"$NIGHT_DEADLINE" '+%F %T')" "$(date '+%F %T')" > "$O/arms.txt"
cat "$H/SHA256SUMS" >> "$O/arms.txt"
thr() { echo $(( $(cat /sys/devices/system/cpu/cpu$T0/thermal_throttle/core_throttle_total_time_ms) + $(cat /sys/devices/system/cpu/cpu$T1/thermal_throttle/core_throttle_total_time_ms) )); }
temp() { night_temp_c || echo 0; }   # by thermal-zone TYPE (night_lib.sh)
perm() { local a=$1 k=$2 s r; s=$(( (k / 2) % ${#a} )); r="${a:s}${a:0:s}"; [ $((k % 2)) = 1 ] && r=$(printf '%s' "$r" | rev); echo "$r"; }
timed_done() { local wl=$1 k=$2 a n=0; for a in A B Z H; do [ -s "$D/$wl.$a.$k.txt" ] && [ -s "$D/$wl.$a.$k.meta" ] && n=$((n + 1)); done; [ "$n" = 4 ]; }
drop_unit() { local wl=$1 k=$2 a; for a in A B Z H; do rm -f "${D:?}/$wl.$a.$k.txt" "${D:?}/$wl.$a.$k.meta"; done; }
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
  if grep -a -q "^CHECK ok $wl\$" "$f.txt"; then FAILS=0; else FAILS=$((FAILS + 1)); echo "$(date +%T) $wl $arm round $k: no CHECK ok ($FAILS in a row; see $f.txt)"; fi
  echo "$(date +%T) $wl $arm round $k done"
  [ "$FAILS" -ge 3 ] && { echo "3 runs in a row without CHECK ok: stop; outputs in $D"; night_release; exit 1; }
  return 0; }
unit() { # wl k
  local wl=$1 k=$2 a
  timed_done "$wl" "$k" && return 0
  night_take || { echo "$(date +%T) deadline: $wl round $k not started"; analyse; exit 75; }
  for a in $(perm ABZH "$k" | grep -o .); do
    timed "$wl" "$a" "$k" || { night_release; drop_unit "$wl" "$k"; echo "$(date +%T) $wl round $k dropped (deadline + 30 min)"; analyse; exit 75; }
  done
  night_release
  if [ "$k" = 0 ]; then for a in A B Z H; do grep -a -q "^CHECK ok $wl\$" "$D/$wl.$a.0.txt" || { echo "$(date +%T) round 0 failed its checks ($wl $a)"; exit 2; }; done; fi; }
round() { local u; for u in $UL; do unit "$u" "$1"; done; }
sweep
for k in $(seq 0 "$N"); do round "$k"; done
while :; do
  analyse; [ $SCORE_RC = 0 ] && break
  [ $SCORE_RC = 3 ] || { echo "score.py failed (rc $SCORE_RC): see $O/score.out"; exit 1; }
  a=$(last_round); [ "$a" -ge "$MAX" ] && break
  for k in $((a + 1)) $((a + 2)); do [ "$k" -le "$MAX" ] && round "$k"; done
done
echo "rounds 0..$(last_round); weak list ($O/weak.txt):"; cat "$O/weak.txt"; grep -E "^==|clean pairs|VERDICT|median" "$O/ab.txt" | tail -40; echo ALLDONE
