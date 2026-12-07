#!/usr/bin/env bash
# REMOVE WHEN: the upstream PR for ArcadeData/arcadedb#10656 (varint reads allocate a long[2]) is merged or withdrawn and the numbers are in it (README.md in this folder).
# run_ab.sh (timed): wall time of read-heavy phases, engine jars A = main 9b7cd9a5eb, B = main + perf/10656-varint-no-alloc (49eea554c6), Z = A again (the A/A control). Two JVM families (separate gating families):
#   g1 = JDK 25, the JVM's default collector (G1), models the arcadedb-jvm wheel; ser = JDK 21, Serial GC, -Xmn48m, models the native library. Program VarintWall.java (README.md: phases, CHECKs, rule). Launcher: run1.sh of the regression sweep (docker, cores $CPUS).
# One UNIT = one family of one round, all three arms, under ONE hold of the shared timed lock (night_lib.sh night_take/night_release). night_arm_gate (night_lib.sh) runs before every timed arm: night_gate, then the arms after the first wait until the
# package is within 2 C of the first arm's start temperature (at most NIGHT_COOL_CAP_S, default 120 s); pkg_c is read right after it. Arm order inside a unit: the arm string ABZ rotated by (k/2) positions and REVERSED on odd rounds (ABBA over blocks of rounds); round 0 is dropped by ab.py.
# Template database: built ONCE from the A jars on first start (untimed, lock held, cores $CPUS), pinned by $TPL.sha; each run copies it inside the container before the clock starts.
# Stop rule (score.py): rounds 0..NROUNDS (default 12), then +2 rounds until score.py finds nothing weak, at most round MAXR (default 22).
# Deadline: no unit starts after $NIGHT_DEADLINE (the queue's; by hand without one: now + 12 h); a unit that cannot finish by DEADLINE + 30 min is deleted whole and the script exits 75; at every start a unit with only some of its runs finished is deleted too.
# Exit 0 = ALLDONE (ab-score.md says whether it is weak at the cap), 75 = paused (resume by starting again), 1 = refused (a pinned file, the template or the OUT directory changed) or 3 runs in a row without CHECK ok or score.py crashed, 2 = template build failed.
# Env: OUT (default ab, relative to this folder), NROUNDS, MAXR (a given NROUNDS also caps the top-up unless MAXR is given: dry runs), CPUS (default 6,7; dry runs 14,15), NIGHT_DRY=1 (no gates, no cool-down), NIGHT_LOCK (dry runs: a throwaway), ND / NV / DEG / REPS (dry runs: smaller shapes).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1; . "$H/../laptop-night-queue-20261022/night_lib.sh"
export NIGHT_DEADLINE=${NIGHT_DEADLINE:-$(( $(date +%s) + 43200 ))}
N=${NROUNDS:-12}; MAX=${MAXR:-${NROUNDS:-22}}; [ "$MAX" -lt "$N" ] && MAX=$N
CPUS=${CPUS:-6,7}; T0=${CPUS%,*}; T1=${CPUS#*,}; export CPUS; export CS_FROM_RUN_AB=1   # run_one.sh refuses cores 6,7 without it
O=${OUT:-ab}; case $O in /*) ;; *) O=$H/$O;; esac; D=$O/ab; mkdir -p "$D" "$BS"
( cd "$H" && nice -n 19 sha256sum -c --quiet SHA256SUMS ) || { echo "pinned file changed: stop"; exit 1; }
tpl_hash() { ( cd "$TPL/db" && find . -type f | sort | xargs sha256sum | sha256sum | cut -c1-64 ); }
ensure_tpl() {
  if [ -s "$TPL.sha" ] && [ -d "$TPL/db" ]; then return 0; fi
  night_take || { echo "$(date +%T) deadline before the template build"; exit 75; }
  rm -rf "$TPL"; mkdir -p "$TPL"; local ob=$BS/tpl-build-$ND-$NV-$DEG
  echo "$(date +%T) building the template $TPL (untimed, lock held)"
  ( export CORES=$CPUS NICE=0 XMX=3g MEM=5g TMO=7200 GATE_WAIT=1800 JVMFLAGS="$JOPTS" ODIR="$TPL" NODB=1
    "$RUN1" "$H/VarintWall.java" "$LIB_A" 21 "$ob" build /o/db "$ND" "$NV" "$DEG" > /dev/null 2>&1 )
  if grep -a -q "^BUILT D=$ND V=$NV E=$((NV * DEG)) " "$ob.txt" 2> /dev/null; then tpl_hash > "$TPL.sha"; else rm -rf "$TPL"; night_release; echo "template build failed (see $ob.raw)"; exit 2; fi
  night_release; echo "$(date +%T) template built: $(cat "$TPL.sha")"
}
ensure_tpl
[ "$(nice -n 19 bash -c "$(declare -f tpl_hash); TPL=$TPL; tpl_hash")" = "$(cat "$TPL.sha")" ] || { echo "template $TPL changed since it was built: stop"; exit 1; }
if [ -s "$O/tpl.sha" ] && [ "$(cat "$O/tpl.sha")" != "$(cat "$TPL.sha")" ]; then echo "$O was started on template $(cat "$O/tpl.sha"), now $(cat "$TPL.sha"): stop (use another OUT)"; exit 1; fi
cp "$TPL.sha" "$O/tpl.sha"
printf 'A,Z = %s (engine jar %s)\nB = %s (engine jar %s)\nfamilies: g1 = JDK %s %s ; ser = JDK %s %s\nshapes ND=%s NV=%s DEG=%s, reps: %s, heap -Xmx%s in a %s container, cores %s nice 0\ntemplate %s sha %s\n%s; %s; rounds %s cap %s; deadline %s; started %s\n' \
  "$COMMIT_A" "$(sha256sum "$LIB_A"/arcadedb-engine-*.jar | cut -c1-16)" "$COMMIT_B" "$(sha256sum "$LIB_B"/arcadedb-engine-*.jar | cut -c1-16)" "$(fam_jdk g1)" "(default GC)" "$(fam_jdk ser)" "-XX:+UseSerialGC -Xmn48m" \
  "$ND" "$NV" "$DEG" "$REPS" "$XMX" "$MEM" "$CPUS" "$TPL" "$(cat "$TPL.sha")" "$(uname -r)" "$(grep -m1 'model name' /proc/cpuinfo)" "$N" "$MAX" "$(date -d @"$NIGHT_DEADLINE" '+%F %T')" "$(date '+%F %T')" > "$O/arms.txt"
cat "$H/SHA256SUMS" >> "$O/arms.txt"
thr() { echo $(( $(cat /sys/devices/system/cpu/cpu$T0/thermal_throttle/core_throttle_total_time_ms) + $(cat /sys/devices/system/cpu/cpu$T1/thermal_throttle/core_throttle_total_time_ms) )); }
temp() { night_temp_c || echo 0; }   # by thermal-zone TYPE (night_lib.sh)
arms_of() { echo ABZ; }
perm() { local a=$1 k=$2 s r; s=$(( (k / 2) % ${#a} )); r="${a:s}${a:0:s}"; [ $((k % 2)) = 1 ] && r=$(printf '%s' "$r" | rev); echo "$r"; }
timed_done() { local fam=$1 k=$2 a n=0 t=0; for a in $(arms_of | grep -o .); do t=$((t + 1)); [ -s "$D/$fam.$a.$k.txt" ] && [ -s "$D/$fam.$a.$k.meta" ] && n=$((n + 1)); done; [ "$n" = "$t" ]; }
drop_unit() { local fam=$1 k=$2 a; for a in $(arms_of | grep -o .); do rm -f "${D:?}/$fam.$a.$k".{txt,meta,raw,stderr}; done; }
sweep() { local f p fam k; for f in "$D"/*.txt "$D"/*.meta; do [ -e "$f" ] || continue; p=$(basename "${f%.*}"); fam=${p%%.*}; k=${p##*.}
  timed_done "$fam" "$k" || { echo "$(date +%T) unit $fam round $k incomplete from an earlier start: deleted"; drop_unit "$fam" "$k"; }; done; }
last_round() { local f k m=-1 p; for f in "$D"/*.meta; do [ -e "$f" ] || continue; p=$(basename "${f%.meta}"); k=${p##*.}; [ "$k" -gt "$m" ] && m=$k; done; echo "$m"; }
analyse() { # ab.py figures, ab-score.md, ab.txt, weak.txt; under the lock when it is free (the queue may be timing), at low priority
  if night_take; then nice -n 19 python3 -I "$H/score.py" "$O" > "$O/score.out" 2>&1; SCORE_RC=$?; night_release; else nice -n 19 python3 -I "$H/score.py" "$O" > "$O/score.out" 2>&1; SCORE_RC=$?; fi; }
FAILS=0; SCORE_RC=0
timed() { # fam arm k: 0 done, 1 night_arm_gate gave up (drop the unit), 3 the launcher's memory gate skipped the run; exits 1 after three runs in a row without CHECK ok
  local fam=$1 arm=$2 k=$3 f=$D/$1.$2.$3 t0 p0 m0
  [ -s "$f.txt" ] && [ -s "$f.meta" ] && return 0
  night_arm_gate || return 1
  p0=$(temp); m0=$(thr); t0=$(date +%s.%N)
  "$H/run_one.sh" "$fam" "$arm" "$f" > /dev/null 2>&1
  echo "{\"t0\": $t0, \"t1\": $(date +%s.%N), \"pkg_c\": $p0, \"throttle_ms\": $(( $(thr) - m0 ))}" > "$f.meta"
  if grep -a -q '^# SKIPPED' "$f.txt" 2> /dev/null; then rm -f "$f".{txt,meta,raw,stderr}; return 3; fi
  if grep -a -q '^CHECK ok varint' "$f.txt" 2> /dev/null; then FAILS=0; else FAILS=$((FAILS + 1)); echo "$(date +%T) $fam $arm round $k: no CHECK ok ($FAILS in a row; see $f.txt)"; fi
  echo "$(date +%T) $fam $arm round $k done: $(grep -a -m1 '^RESULT iterate_all' "$f.txt" | sed 's/^RESULT //')"
  [ "$FAILS" -ge 3 ] && { echo "3 runs in a row without CHECK ok: stop; outputs in $D"; night_release; exit 1; }
  return 0; }
unit() { # fam k
  local fam=$1 k=$2 a rc
  timed_done "$fam" "$k" && return 0
  night_take || { echo "$(date +%T) deadline: $fam round $k not started"; analyse; exit 75; }
  for a in $(perm "$(arms_of)" "$k" | grep -o .); do
    timed "$fam" "$a" "$k"; rc=$?
    [ $rc = 0 ] && continue
    night_release; drop_unit "$fam" "$k"
    [ $rc = 3 ] && echo "$(date +%T) $fam round $k dropped: the launcher's memory gate skipped a run (MemAvailable); resume later" || echo "$(date +%T) $fam round $k dropped (deadline + 30 min)"
    analyse; exit 75
  done
  night_release
  if [ "$k" = 0 ]; then for a in $(arms_of | grep -o .); do grep -a -q '^CHECK ok varint' "$D/$fam.$a.0.txt" || { echo "$(date +%T) round 0 failed its checks ($fam $a)"; exit 2; }; done; fi; }
round() { local f; for f in $FAMS; do unit "$f" "$1"; done; }
sweep
for k in $(seq 0 "$N"); do round "$k"; done
while :; do
  analyse; [ $SCORE_RC = 0 ] && break
  [ $SCORE_RC = 3 ] || { echo "score.py failed (rc $SCORE_RC): see $O/score.out"; exit 1; }
  a=$(last_round); [ "$a" -ge "$MAX" ] && break
  for k in $((a + 1)) $((a + 2)); do [ "$k" -le "$MAX" ] && round "$k"; done
done
echo "rounds 0..$(last_round); weak list ($O/weak.txt):"; cat "$O/weak.txt"; tail -n 12 "$O/ab-score.md"; echo ALLDONE
