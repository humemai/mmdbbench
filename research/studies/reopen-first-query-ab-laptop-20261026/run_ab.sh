#!/usr/bin/env bash
# REMOVE WHEN: the reopen-first-query-ab-laptop study (README in this folder) is finished and its verdicts are folded into the which-package / agent-memory docs and backlog M-01.
# run_ab.sh (timed): opening an EXISTING database and its first queries on the two shipped merged wheels. A = native `arcadedb` (the reference), B = `arcadedb-jvm`, Z = native again (A/A control); all import as `arcadedb`; heaps in env.sh (JVM default, native equal explicit -Xmx).
# Units (reopen_ab.py, README): d1 d2 d3 d4 d4w. UNITS=<comma list> runs a subset (use a separate OUT per subset); the subset, REPS and the template MANIFEST are written to $OUT and may not change in an OUT.
# TEMPLATES (tpl.sh): built ONCE (untimed, outside the rounds) in the first lock hold if $TPL/MANIFEST is missing, pinned by MANIFEST (tree sha256), verified at every start; every run copies its template (the copy is not timed, run_one.sh).
# One UNIT = one workload unit of one round, all its arms with REPS (default 3) consecutive fresh processes each (9 runs), under ONE hold of the shared timed lock (night_lib.sh night_take/night_release). night_arm_gate (night_lib.sh, DECISIONS #214) runs before every timed run:
# night_gate, then the runs after the first wait until the package is within 2 C of the first run's start temperature (at most NIGHT_COOL_CAP_S, default 120 s); pkg_c is read right after it. Arm order inside a unit: the arm string ABZ rotated by (k/2) positions
# and REVERSED on odd rounds, so every pair of arms is in both orders in each block of two rounds (ABBA); the REPS runs of one arm are back to back (a cell); round 0 is dropped by ab.py (warm-up). score.py takes the MEDIAN of a cell's REPS per figure as the round's value.
# SIDECARS (untimed, inside the d4 unit's lock hold, after its timed runs; rounds < SIDE, default 3): the d4 heap sweep: arms B and A with an explicit -Xmx of each SWEEP_HEAPS value (env.sh) on BOTH wheels -> $OUT/side/heap.<arm>.<heap>.<k>.txt (score.py: heap-sweep.md; information, never gating).
# Stop rule (score.py): rounds 0..NROUNDS (default 12), then +2 rounds until every gating figure has >= 10 clean pairs and a relative 95% CI width <= 0.10 and the A/A rule holds, at most round MAXR (default 24).
# Deadline: no unit starts after $NIGHT_DEADLINE (the queue's; by hand without one: now + 12 h); a unit that cannot finish by DEADLINE + 30 min (night_arm_gate gave up) is deleted whole and the script exits 75; at every start a unit with
# only some of its timed runs finished (e.g. after a SIGTERM) is deleted too. Finished units are skipped, so the study resumes over several nights.
# Exit 0 = ALLDONE (ab-score.md says whether it is weak at the cap), 75 = paused, 1 = refused (a pinned file, a tree, a template, the unit list, REPS or the OUT directory's wheels changed), the workloads fail (3 runs in a row without CHECK ok) or score.py crashed, 2 = round 0 failed its checks.
# Env: OUT (default ab, relative to this folder), UNITS, REPS, SIDE, NROUNDS, MAXR (a given NROUNDS also caps the top-up unless MAXR is given: dry runs), CPUS (default 6,7; dry runs 14,15), SCALE / TPL / WORK (dry runs: small templates of their own), NICE no,
# NIGHT_DRY=1 (no gates, no cool-down), NIGHT_LOCK (dry runs: a throwaway).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1; . "$H/../laptop-night-queue-20261022/night_lib.sh"
export NIGHT_DEADLINE=${NIGHT_DEADLINE:-$(( $(date +%s) + 43200 ))}
N=${NROUNDS:-12}; MAX=${MAXR:-${NROUNDS:-24}}; [ "$MAX" -lt "$N" ] && MAX=$N; SIDE=${SIDE:-3}; REPS=${REPS:-3}
CPUS=${CPUS:-6,7}; T0=${CPUS%,*}; T1=${CPUS#*,}; export CPUS; export CS_FROM_RUN_AB=1   # run_one.sh / tpl.sh refuse cores 6,7 without it
UL=${UNITS:-$UNITS_ALL}; UL=${UL//,/ }
for u in $UL; do case " $UNITS_ALL " in *" $u "*) ;; *) echo "unknown unit '$u' (known: $UNITS_ALL)"; exit 1;; esac; done
UL=$(for u in $UNITS_ALL; do case " $UL " in *" $u "*) echo "$u";; esac; done | tr '\n' ' '); UL=${UL% }   # canonical order
O=${OUT:-ab}; case $O in /*) ;; *) O=$H/$O;; esac; D=$O/ab; mkdir -p "$D" "$O/side" "$WORK" "$TPL"
if [ -s "$O/wheel.txt" ] && [ "$(cat "$O/wheel.txt")" != "$WHEEL_ID" ]; then echo "$O was started on '$(cat "$O/wheel.txt")', now '$WHEEL_ID': stop (use another OUT)"; exit 1; fi
if [ -s "$O/units.txt" ] && [ "$(cat "$O/units.txt")" != "$UL reps=$REPS" ]; then echo "$O was started with '$(cat "$O/units.txt")', now '$UL reps=$REPS': stop (use another OUT)"; exit 1; fi
nice -n 19 bash "$H/prep.sh" || exit 1
( cd "$H" && nice -n 19 sha256sum -c --quiet SHA256SUMS ) || { echo "pinned file changed: stop"; exit 1; }
if [ ! -s "$TPL/MANIFEST" ]; then   # the one-off template build (untimed) inside a lock hold: it uses the timed cores
  night_take || { echo "$(date +%T) deadline before the template build"; exit 75; }
  bash "$H/tpl.sh" build || { night_release; echo "template build failed: stop"; exit 1; }
  night_release
fi
nice -n 19 bash "$H/tpl.sh" verify || exit 1
if [ -s "$O/templates.txt" ] && ! cmp -s "$O/templates.txt" "$TPL/MANIFEST"; then echo "$O was started on other templates (see $O/templates.txt vs $TPL/MANIFEST): stop (use another OUT)"; exit 1; fi
echo "$WHEEL_ID" > "$O/wheel.txt"; echo "$UL reps=$REPS" > "$O/units.txt"; echo "$REPS" > "$O/reps.txt"; cp "$TPL/MANIFEST" "$O/templates.txt"
printf 'arms: A native (arcadedb), B JVM (arcadedb-jvm), Z native again (A/A); wheels from ArcadeData/arcadedb-python main e60a748617\nnative sha256 %s, tree %s\njvm sha256 %s, tree %s\nheap: %s\npython %s, numpy %s (template build only), JPype1 %s (JVM arm only)\nunits: %s; reps per arm and unit: %s; sidecar heap sweep rounds < %s over %s\ntemplates: %s (MANIFEST in templates.txt)\ncpus %s; %s; %s; rounds %s cap %s; deadline %s; started %s\n' \
  "$NAT_SHA" "$NAT_TREE_SHA" "$JVM_SHA" "$JVM_TREE_SHA" "$HEAP_NOTE" "$PYV" "$NP" "$JP" "$UL" "$REPS" "$SIDE" "$SWEEP_HEAPS" "$TPL" "$CPUS" "$(uname -r)" "$(grep -m1 'model name' /proc/cpuinfo)" "$N" "$MAX" "$(date -d @"$NIGHT_DEADLINE" '+%F %T')" "$(date '+%F %T')" > "$O/arms.txt"
cat "$H/SHA256SUMS" >> "$O/arms.txt"
thr() { echo $(( $(cat /sys/devices/system/cpu/cpu$T0/thermal_throttle/core_throttle_total_time_ms) + $(cat /sys/devices/system/cpu/cpu$T1/thermal_throttle/core_throttle_total_time_ms) )); }
temp() { night_temp_c || echo 0; }   # by thermal-zone TYPE (night_lib.sh)
perm() { local a=$1 k=$2 s r; s=$(( (k / 2) % ${#a} )); r="${a:s}${a:0:s}"; [ $((k % 2)) = 1 ] && r=$(printf '%s' "$r" | rev); echo "$r"; }
timed_done() { local wl=$1 k=$2 a r n=0; for a in A B Z; do for r in $(seq 0 $((REPS - 1))); do [ -s "$D/$wl.$a.$k.$r.txt" ] && [ -s "$D/$wl.$a.$k.$r.meta" ] && n=$((n + 1)); done; done; [ "$n" = $((3 * REPS)) ]; }
drop_unit() { local wl=$1 k=$2 a r; for a in A B Z; do for r in $(seq 0 $((REPS - 1))); do rm -f "${D:?}/$wl.$a.$k.$r.txt" "${D:?}/$wl.$a.$k.$r.meta"; done; done; }
sweep() { local f p wl a k r; for f in "$D"/*.txt "$D"/*.meta; do [ -e "$f" ] || continue; p=$(basename "${f%.*}"); IFS=. read -r wl a k r <<< "$p"
  timed_done "$wl" "$k" || { echo "$(date +%T) unit $wl round $k incomplete from an earlier start: deleted"; drop_unit "$wl" "$k"; }; done; }
last_round() { local f k m=-1 p; for f in "$D"/*.meta; do [ -e "$f" ] || continue; p=$(basename "${f%.meta}"); k=${p#*.*.}; k=${k%%.*}; [ "$k" -gt "$m" ] && m=$k; done; echo "$m"; }
analyse() { # ab.py figures, ab-score.md, ab.txt, weak.txt, heap-sweep.md; under the lock when it is free (the queue may be timing), at low priority
  if night_take; then nice -n 19 python3 -I "$H/score.py" "$O" > "$O/score.out" 2>&1; SCORE_RC=$?; night_release; else nice -n 19 python3 -I "$H/score.py" "$O" > "$O/score.out" 2>&1; SCORE_RC=$?; fi; }
FAILS=0; SCORE_RC=0
timed() { # wl arm k r: 0 done, 1 night_arm_gate gave up (drop the unit); exits 1 after three runs in a row without CHECK ok
  local wl=$1 arm=$2 k=$3 r=$4 f=$D/$1.$2.$3.$4 t0 p0 m0
  [ -s "$f.txt" ] && [ -s "$f.meta" ] && return 0
  night_arm_gate || return 1
  p0=$(temp); m0=$(thr); t0=$(date +%s.%N)
  "$H/run_one.sh" "$arm" "$wl" > "$f.txt" 2>&1
  echo "{\"t0\": $t0, \"t1\": $(date +%s.%N), \"pkg_c\": $p0, \"throttle_ms\": $(( $(thr) - m0 ))}" > "$f.meta"
  if grep -a -q "^CHECK ok $wl\$" "$f.txt"; then FAILS=0; else FAILS=$((FAILS + 1)); echo "$(date +%T) $wl $arm round $k rep $r: no CHECK ok ($FAILS in a row; see $f.txt)"; fi
  echo "$(date +%T) $wl $arm round $k rep $r done"
  [ "$FAILS" -ge 3 ] && { echo "3 runs in a row without CHECK ok: stop; outputs in $D"; night_release; exit 1; }
  return 0; }
sidewant() { [ "$1" = d4 ] && [ "$2" -lt "$SIDE" ]; }   # $1 wl, $2 k
side_done() { local a h; sidewant "$1" "$2" || return 0; for a in A B; do for h in $SWEEP_HEAPS; do [ -s "$O/side/heap.$a.$h.$2.txt" ] || return 1; done; done; return 0; }
sideheap() { # arm heap k: the untimed heap-sweep run (explicit -Xmx on this wheel) -> $O/side/heap.<arm>.<heap>.<k>.txt
  local f=$O/side/heap.$1.$2.$3.txt; [ -s "$f" ] && return 0
  "$H/run_one.sh" "$1" d4 "$2" > "$f.tmp" 2>&1; mv "$f.tmp" "$f"; echo "$(date +%T) sidecar heap $1 $2 round $3 done"; }
unit() { # wl k
  local wl=$1 k=$2 a r h
  timed_done "$wl" "$k" && side_done "$wl" "$k" && return 0
  night_take || { echo "$(date +%T) deadline: $wl round $k not started"; analyse; exit 75; }
  for a in $(perm ABZ "$k" | grep -o .); do
    for r in $(seq 0 $((REPS - 1))); do
      timed "$wl" "$a" "$k" "$r" || { night_release; drop_unit "$wl" "$k"; echo "$(date +%T) $wl round $k dropped (deadline + 30 min)"; analyse; exit 75; }
    done
  done
  if sidewant "$wl" "$k"; then for a in B A; do for h in $SWEEP_HEAPS; do sideheap "$a" "$h" "$k"; done; done; fi
  night_release
  if [ "$k" = 0 ]; then for a in A B Z; do for r in $(seq 0 $((REPS - 1))); do grep -a -q "^CHECK ok $wl\$" "$D/$wl.$a.0.$r.txt" || { echo "$(date +%T) round 0 failed its checks ($wl $a rep $r)"; exit 2; }; done; done; fi; }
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
