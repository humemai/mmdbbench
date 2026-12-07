#!/usr/bin/env bash
# REMOVE WHEN: the jvm-gc-ab-laptop study (README in this folder) is finished and its verdict is folded into DECISIONS (JVM collector default / documented options of arcadedb-jvm).
# run_ab.sh (timed): JVM garbage collector A/B on the JVM wheel (arcadedb-jvm, import arcadedb, the bindings' default heap; env.sh). Arms for EVERY workload: A default (G1), B ParallelGC, C Shenandoah generational, D ZGC (generational), Z = A again (A/A control).
# Workloads: docs = insert_many of 1M mixed documents; graph = GraphBatch 200k vertices + 500k edges; read = p50/p99 of point lookups, 2-hop Cypher, GROUP BY and vector search on a copy of the template database (gc_ab.py, README.md: the rule).
# Ratios B/A, C/A, D/A (< 1 = the collector is faster / smaller); Z/A is the A/A control.
# One UNIT = one workload of one round, all its arms, under ONE hold of the shared timed lock (night_lib.sh night_take/night_release). night_arm_gate (night_lib.sh, DECISIONS #214) runs before every timed arm: night_gate, then the
# arms after the first wait until the package is within 2 C of the first arm's start temperature (at most NIGHT_COOL_CAP_S, default 120 s); pkg_c is read right after it. Arm order inside a unit: the arm string rotated by (k/2) positions
# and REVERSED on odd rounds, so every pair of arms is in both orders in each block of two rounds (ABBA); round 0 is dropped by ab.py (warm-up).
# SIDECARS (untimed, inside the unit's lock hold, after its timed runs; rounds < SIDE, default 4; arms A B C D, every workload): the same process with the JVM's own -Xlog:gc,safepoint log in a file -> $OUT/side/<wl>.<arm>.<k>.gc (gcsum.py JSON: pauses, p99/max, explicit System.gc() count).
# Stop rule (score.py): rounds 0..NROUNDS (default 12), then +2 rounds until every gating figure has >= 10 clean pairs (and the ingest/p50 CIs are <= 0.10 wide), at most round MAXR (default 30).
# Deadline: no unit starts after $NIGHT_DEADLINE (the queue's; by hand without one: now + 12 h); a unit that cannot finish by DEADLINE + 30 min (night_arm_gate gave up) is deleted whole and the script exits 75; at every start a unit with
# only some of its timed runs finished (e.g. after a SIGTERM) is deleted too. Finished units are skipped, so the study resumes over several nights.
# Exit 0 = ALLDONE (ab-score.md says whether it is weak at the cap), 75 = paused, 1 = refused (a pinned file, a tree, the template or the OUT directory's wheel changed), the workloads fail (3 runs in a row without CHECK ok) or score.py crashed.
# Env: OUT (default ab, relative to this folder), NROUNDS, MAXR (a given NROUNDS also caps the top-up unless MAXR is given: dry runs), SIDE, CPUS (default 6,7; dry runs 14,15), NICE no, NIGHT_DRY=1 (no gates, no cool-down), NIGHT_LOCK (dry
# runs: a throwaway), DOCS_N / GRAPH_NV / GRAPH_NE / READ_* (dry runs: smaller shapes), TPL / WANT_DB (dry runs: a small throwaway template).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1; . "$H/../laptop-night-queue-20261022/night_lib.sh"
export NIGHT_DEADLINE=${NIGHT_DEADLINE:-$(( $(date +%s) + 43200 ))}
N=${NROUNDS:-12}; MAX=${MAXR:-${NROUNDS:-30}}; [ "$MAX" -lt "$N" ] && MAX=$N; SIDE=${SIDE:-4}
CPUS=${CPUS:-6,7}; T0=${CPUS%,*}; T1=${CPUS#*,}; export CPUS; export CS_FROM_RUN_AB=1   # run_one.sh refuses cores 6,7 without it
O=${OUT:-ab}; case $O in /*) ;; *) O=$H/$O;; esac; D=$O/ab; mkdir -p "$D" "$O/side" "$WORK"
if [ -s "$O/wheel.txt" ] && [ "$(cat "$O/wheel.txt")" != "$WHEEL $WANT_SHA $WANT_DB" ]; then echo "$O was started on '$(cat "$O/wheel.txt")', now '$WHEEL $WANT_SHA $WANT_DB': stop (use another OUT)"; exit 1; fi
nice -n 19 bash "$H/prep.sh" || exit 1
( cd "$H" && nice -n 19 sha256sum -c --quiet SHA256SUMS ) || { echo "pinned file changed: stop"; exit 1; }
echo "$WHEEL $WANT_SHA $WANT_DB" > "$O/wheel.txt"
printf 'wheel %s (%s)\nsha256 %s, tree %s\ntemplate database %s (tree hash %s)\njvm heap: %s (sidecars add %s)\narms (all workloads): %s\nworkloads: docs insert_many 1M, graph_batch 200k/500k, read (pt/hop/grp/vec p50+p99)\npython %s, numpy %s\ncpus %s; %s; %s; rounds %s cap %s; sidecars rounds < %s; deadline %s; started %s\n' \
  "$WHEEL_FILE" "$WHEEL" "$WANT_SHA" "$WANT_TREE" "$TPL" "${WANT_DB:-unpinned (dry run)}" "$JVM_HEAP_NOTE" "$SIDE_FLAGS" "$ARMS_NOTE" "$PYV" "$NP" "$CPUS" "$(uname -r)" "$(grep -m1 'model name' /proc/cpuinfo)" "$N" "$MAX" "$SIDE" "$(date -d @"$NIGHT_DEADLINE" '+%F %T')" "$(date '+%F %T')" > "$O/arms.txt"
cat "$H/SHA256SUMS" >> "$O/arms.txt"
thr() { echo $(( $(cat /sys/devices/system/cpu/cpu$T0/thermal_throttle/core_throttle_total_time_ms) + $(cat /sys/devices/system/cpu/cpu$T1/thermal_throttle/core_throttle_total_time_ms) )); }
temp() { night_temp_c || echo 0; }   # by thermal-zone TYPE (night_lib.sh)
arms_of() { echo ABCDZ; }
side_arms_of() { echo ABCD; }
perm() { local a=$1 k=$2 s r; s=$(( (k / 2) % ${#a} )); r="${a:s}${a:0:s}"; [ $((k % 2)) = 1 ] && r=$(printf '%s' "$r" | rev); echo "$r"; }
sidewant() { [ "$2" -lt "$SIDE" ] && echo 1; }   # $1 wl, $2 k
timed_done() { local wl=$1 k=$2 a n=0 t=0; for a in $(arms_of "$wl" | grep -o .); do t=$((t + 1)); [ -s "$D/$wl.$a.$k.txt" ] && [ -s "$D/$wl.$a.$k.meta" ] && n=$((n + 1)); done; [ "$n" = "$t" ]; }
side_done() { local wl=$1 k=$2 a; [ -z "$(sidewant "$wl" "$k")" ] && return 0; for a in $(side_arms_of "$wl" | grep -o .); do [ -s "$O/side/$wl.$a.$k.gc" ] || return 1; done; return 0; }
drop_unit() { local wl=$1 k=$2 a; for a in $(arms_of "$wl" | grep -o .); do rm -f "${D:?}/$wl.$a.$k.txt" "${D:?}/$wl.$a.$k.meta"; rm -f "${O:?}/side/$wl.$a.$k.gc" "${O:?}/side/$wl.$a.$k.gc.tmp"; done; }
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
side() { # wl arm k: the untimed GC-log run -> $O/side/<wl>.<arm>.<k>.gc
  local f=$O/side/$1.$2.$3.gc; [ -s "$f" ] && return 0
  TAG=$3 "$H/run_one.sh" "$2" "$1" side 2> /dev/null | grep -a "^GCSUM " | sed 's/^GCSUM //' > "$f.tmp"
  if [ -s "$f.tmp" ]; then mv "$f.tmp" "$f"; else rm -f "${f:?}.tmp"; echo "$(date +%T) sidecar $1 $2 round $3: no GC summary"; fi; }
unit() { # wl k
  local wl=$1 k=$2 a
  timed_done "$wl" "$k" && side_done "$wl" "$k" && return 0
  night_take || { echo "$(date +%T) deadline: $wl round $k not started"; analyse; exit 75; }
  for a in $(perm "$(arms_of "$wl")" "$k" | grep -o .); do
    timed "$wl" "$a" "$k" || { night_release; drop_unit "$wl" "$k"; echo "$(date +%T) $wl round $k dropped (deadline + 30 min)"; analyse; exit 75; }
  done
  if [ -n "$(sidewant "$wl" "$k")" ]; then for a in $(side_arms_of "$wl" | grep -o .); do side "$wl" "$a" "$k"; done; fi
  night_release
  if [ "$k" = 0 ]; then for a in $(arms_of "$wl" | grep -o .); do grep -a -q "^CHECK ok $wl" "$D/$wl.$a.0.txt" || { echo "$(date +%T) round 0 failed its checks ($wl $a)"; exit 2; }; done; fi; }
round() { unit docs "$1"; unit graph "$1"; unit read "$1"; }
sweep
for k in $(seq 0 "$N"); do round "$k"; done
while :; do
  analyse; [ $SCORE_RC = 0 ] && break
  [ $SCORE_RC = 3 ] || { echo "score.py failed (rc $SCORE_RC): see $O/score.out"; exit 1; }
  a=$(last_round); [ "$a" -ge "$MAX" ] && break
  for k in $((a + 1)) $((a + 2)); do [ "$k" -le "$MAX" ] && round "$k"; done
done
echo "rounds 0..$(last_round); weak list ($O/weak.txt):"; cat "$O/weak.txt"; grep -E "^==|clean pairs|VERDICT|median" "$O/ab.txt"; echo ALLDONE
