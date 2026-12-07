#!/usr/bin/env bash
# REMOVE WHEN: the ghost-edge-probe-10658-laptop study (README in this folder) is finished and its table is posted on ArcadeData/arcadedb#10658.
# run_ab.sh (timed): cost of #10458's ghost-edge probe on Cypher/SQL graph queries. Engine jars in docker (GhostProbe.java): A = upstream main 9b7cd9a5eb, B = the same commit with the probe skipped (probe-off.patch, a local throwaway build), Z = A again (A/A).
# Two workloads (graph shapes): am (agent-memory-like, 100k vertices, power-law out-degree mean 5) and dn (dense, 30k vertices, out-degree 40); each run = one fresh JVM that runs 15 query shapes (GhostProbe.java).
# One UNIT = one workload of one round, all its arms, under ONE hold of the shared timed lock (night_lib.sh night_take/night_release). night_arm_gate (night_lib.sh) runs before every timed arm: night_gate, then the arms after the
# first wait until the package is within 2 C of the first arm's start temperature (at most NIGHT_COOL_CAP_S, default 120 s); pkg_c is read right after it. Arm order inside a unit: the arm string ABZ rotated by (k/2) positions
# and REVERSED on odd rounds, so every pair of arms is in both orders in each block of six rounds; round 0 is dropped by ab.py (warm-up).
# Stop rule (score.py): rounds 0..NROUNDS (default 12), then +2 rounds until every figure has >= 10 clean pairs and a 95% CI width <= 0.10 and the A/A controls are clean, at most round MAXR (default 20).
# Deadline: no unit starts after $NIGHT_DEADLINE (the queue's; by hand without one: now + 12 h); a unit that cannot finish by DEADLINE + 30 min (night_arm_gate gave up) is deleted whole and the script exits 75; at every start a unit
# with only some of its timed runs finished (e.g. after a SIGTERM) is deleted too. Finished units are skipped, so the study resumes over several nights.
# Exit 0 = ALLDONE (ab-score.md says whether it is weak at the cap), 75 = paused, 1 = refused (a pinned file or library changed), the workloads fail (3 runs in a row without CHECK ok) or score.py crashed, 2 = a library is missing / round 0 failed its checks.
# Env: OUT (default ab, relative to this folder), NROUNDS, MAXR (a given NROUNDS also caps the top-up unless MAXR is given: dry runs), CPUS (default 6,7; dry runs 14,15), NIGHT_DRY=1 (no gates, no cool-down), NIGHT_LOCK (dry runs: a throwaway),
# AM_N / DN_N / WARM_S / TIME_S (dry runs: smaller shapes), NICE (dry runs: 19).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1; . "$H/../laptop-night-queue-20261022/night_lib.sh"
export NIGHT_DEADLINE=${NIGHT_DEADLINE:-$(( $(date +%s) + 43200 ))}
N=${NROUNDS:-12}; MAX=${MAXR:-${NROUNDS:-20}}; [ "$MAX" -lt "$N" ] && MAX=$N
CPUS=${CPUS:-6,7}; T0=${CPUS%,*}; T1=${CPUS#*,}; export CPUS; export CORES="$T0-$T1"; export CS_FROM_RUN_AB=1   # run_one.sh refuses cores 6-7 without it
O=${OUT:-ab}; case $O in /*) ;; *) O=$H/$O;; esac; D=$O/ab; mkdir -p "$D" "$WORK"
[ "$CPUS" = 6,7 ] && export NICE=0 || export NICE=${NICE:-19}
# pins: the files of this folder (SHA256SUMS, which lists both engine jars), the dependency jars of the libraries, the commit
( cd "$H" && nice -n 19 sha256sum -c --quiet SHA256SUMS ) || { echo "pinned file changed: stop"; exit 1; }
LA=$(lib_of_arm A); LB=$(lib_of_arm B); [ -d "$LA" ] && [ -d "$LB" ] || { echo "library missing (run build.sh A and B through tools/quiet_build.sh)"; exit 2; }
[ "$(deps_sha "$LA")" = "$(cat "$H/DEPS_SHA")" ] && [ "$(deps_sha "$LB")" = "$(cat "$H/DEPS_SHA")" ] || { echo "dependency jars of a library changed (DEPS_SHA): stop"; exit 1; }
EA=$(engine_jar "$LA"); EB=$(engine_jar "$LB")
PIN="$FULL_SHA $(sha256sum "$EA" | cut -c1-64) $(sha256sum "$EB" | cut -c1-64) $(sha256sum "$H/probe-off.patch" | cut -c1-64)"
if [ -s "$O/pins.txt" ]; then [ "$(cat "$O/pins.txt")" = "$PIN" ] || { echo "$O was started on other pins ('$(cat "$O/pins.txt")'), now '$PIN': stop (use another OUT)"; exit 1; }; else echo "$PIN" > "$O/pins.txt"; fi
printf 'A = upstream main %s, engine jar %s\nB = same commit + probe-off.patch (sha256 %s), engine jar %s\nZ = A again; dependency jars (non-engine) identical in all arms, DEPS_SHA %s\njdk %s image eclipse-temurin:%s-jdk (run1.sh adds -XX:+UseCompactObjectHeaders on 25), G1 default, -Xmx2g in a 3g container, cores %s nice %s\nworkloads: am = "%s", dn = "%s"\n%s; %s; rounds %s cap %s; deadline %s; started %s\n' \
  "$FULL_SHA" "$(sha256sum "$EA" | cut -c1-64)" "$(sha256sum "$H/probe-off.patch" | cut -c1-64)" "$(sha256sum "$EB" | cut -c1-64)" "$(cat "$H/DEPS_SHA")" "$JAVA_IMAGE_JDK" "$JAVA_IMAGE_JDK" "$CORES" "$NICE" "$(args_of am)" "$(args_of dn)" \
  "$(uname -r)" "$(grep -m1 'model name' /proc/cpuinfo)" "$N" "$MAX" "$(date -d @"$NIGHT_DEADLINE" '+%F %T')" "$(date '+%F %T')" > "$O/arms.txt"
cat "$H/SHA256SUMS" >> "$O/arms.txt"
thr() { echo $(( $(cat /sys/devices/system/cpu/cpu$T0/thermal_throttle/core_throttle_total_time_ms) + $(cat /sys/devices/system/cpu/cpu$T1/thermal_throttle/core_throttle_total_time_ms) )); }
temp() { night_temp_c || echo 0; }   # by thermal-zone TYPE (night_lib.sh)
perm() { local a=$1 k=$2 s r; s=$(( (k / 2) % ${#a} )); r="${a:s}${a:0:s}"; [ $((k % 2)) = 1 ] && r=$(printf '%s' "$r" | rev); echo "$r"; }
timed_done() { local wl=$1 k=$2 a n=0 t=0; for a in $(arms_of | grep -o .); do t=$((t + 1)); [ -s "$D/$wl.$a.$k.txt" ] && [ -s "$D/$wl.$a.$k.meta" ] && n=$((n + 1)); done; [ "$n" = "$t" ]; }
drop_unit() { local wl=$1 k=$2 a; for a in $(arms_of | grep -o .); do rm -f "${D:?}/$wl.$a.$k.txt" "${D:?}/$wl.$a.$k.meta"; done; }
sweep() { local f p wl k; for f in "$D"/*.txt "$D"/*.meta; do [ -e "$f" ] || continue; p=$(basename "${f%.*}"); wl=${p%%.*}; k=${p##*.}
  timed_done "$wl" "$k" || { echo "$(date +%T) unit $wl round $k incomplete from an earlier start: deleted"; drop_unit "$wl" "$k"; }; done; }
last_round() { local f k m=-1 p; for f in "$D"/*.meta; do [ -e "$f" ] || continue; p=$(basename "${f%.meta}"); k=${p##*.}; [ "$k" -gt "$m" ] && m=$k; done; echo "$m"; }
analyse() { # ab.py figures, ab-score.md, ab.txt, weak.txt; under the lock when it is free (the queue may be timing), at low priority
  if night_take; then nice -n 19 python3 -I "$H/score.py" "$O" > "$O/score.out" 2>&1; SCORE_RC=$?; night_release; else nice -n 19 python3 -I "$H/score.py" "$O" > "$O/score.out" 2>&1; SCORE_RC=$?; fi; }
FAILS=0; SCORE_RC=0
timed() { # wl arm k: 0 done, 1 night_arm_gate gave up or the memory gate skipped the run (drop the unit); exits 1 after three runs in a row without CHECK ok
  local wl=$1 arm=$2 k=$3 f=$D/$1.$2.$3 t0 p0 m0
  [ -s "$f.txt" ] && [ -s "$f.meta" ] && return 0
  night_arm_gate || return 1
  p0=$(temp); m0=$(thr); t0=$(date +%s.%N)
  "$H/run_one.sh" "$arm" "$wl" > "$f.txt" 2>&1
  echo "{\"t0\": $t0, \"t1\": $(date +%s.%N), \"pkg_c\": $p0, \"throttle_ms\": $(( $(thr) - m0 ))}" > "$f.meta"
  if grep -a -q '^# SKIPPED' "$f.txt"; then rm -f "$f.txt" "$f.meta"; echo "$(date +%T) $wl $arm round $k: memory gate skipped the run"; return 1; fi
  if grep -a -q "^CHECK ok $wl" "$f.txt"; then FAILS=0; else FAILS=$((FAILS + 1)); echo "$(date +%T) $wl $arm round $k: no CHECK ok ($FAILS in a row; see $f.txt)"; fi
  echo "$(date +%T) $wl $arm round $k done"
  [ "$FAILS" -ge 3 ] && { echo "3 runs in a row without CHECK ok: stop; outputs in $D"; night_release; exit 1; }
  return 0; }
unit() { # wl k
  local wl=$1 k=$2 a
  timed_done "$wl" "$k" && return 0
  night_take || { echo "$(date +%T) deadline: $wl round $k not started"; analyse; exit 75; }
  for a in $(perm "$(arms_of)" "$k" | grep -o .); do
    timed "$wl" "$a" "$k" || { night_release; drop_unit "$wl" "$k"; echo "$(date +%T) $wl round $k dropped (deadline + 30 min or memory gate)"; analyse; exit 75; }
  done
  night_release
  if [ "$k" = 0 ]; then for a in $(arms_of | grep -o .); do grep -a -q "^CHECK ok $wl" "$D/$wl.$a.0.txt" || { echo "$(date +%T) round 0 failed its checks ($wl $a)"; exit 2; }; done; fi; }
round() { unit am "$1"; unit dn "$1"; }
sweep
for k in $(seq 0 "$N"); do round "$k"; done
while :; do
  analyse; [ $SCORE_RC = 0 ] && break
  [ $SCORE_RC = 3 ] || { echo "score.py failed (rc $SCORE_RC): see $O/score.out"; exit 1; }
  a=$(last_round); [ "$a" -ge "$MAX" ] && break
  for k in $((a + 1)) $((a + 2)); do [ "$k" -le "$MAX" ] && round "$k"; done
done
echo "rounds 0..$(last_round); weak list ($O/weak.txt):"; cat "$O/weak.txt"; tail -n 3 "$O/score.out"; echo ALLDONE
