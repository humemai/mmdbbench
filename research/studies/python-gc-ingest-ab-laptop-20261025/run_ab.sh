#!/usr/bin/env bash
# REMOVE WHEN: the python-gc-ingest-ab-laptop study (README in this folder) is finished and its verdict is folded into DECISIONS / the bindings docs.
# run_ab.sh (timed): the Python cyclic GC during insert_many, per wheel (jvm = merged-main wheel, native = published dev1; env.sh). Arms: A default, B user-side gc.disable() around the call (documentation tip), C library-side pause (patched
# insert_many, tree C), Z = A again (A/A control). Ratios B/A, C/A (< 1 = the compared arm is faster / smaller); Z/A is the A/A control (gc_ab.py, README.md: the rule).
# One UNIT = one wheel of one round, all four arms, under ONE hold of the shared timed lock (night_lib.sh night_take/night_release). night_arm_gate (night_lib.sh, DECISIONS #214) runs before every timed arm: night_gate, then the arms
# after the first wait until the package is within 2 C of the first arm's start temperature (at most NIGHT_COOL_CAP_S, default 120 s); pkg_c is read right after it. Arm order inside a unit: the arm string rotated by (k/2) positions and
# REVERSED on odd rounds, so every pair of arms is in both orders in each block of two rounds (ABBA); round 0 is dropped by ab.py (warm-up). Per round: one unit per wheel in KINDS (jvm, then native).
# Stop rule (score.py): rounds 0..NROUNDS (default 12), then +2 rounds until the insert-wall figure of B and C has >= 10 clean pairs and a 95% CI width <= 0.10 and both A/A controls have >= 10 clean pairs, at most round MAXR (default 30).
# Deadline: no unit starts after $NIGHT_DEADLINE (the queue's; by hand without one: now + 12 h); a unit that cannot finish by DEADLINE + 30 min (night_arm_gate gave up) is deleted whole and the script exits 75; at every start a unit with
# only some of its timed runs finished (e.g. after a SIGTERM) is deleted too. Finished units are skipped, so the study resumes over several nights.
# Exit 0 = ALLDONE (ab-score.md says whether it is weak at the cap), 75 = paused, 1 = refused (a pinned file or a tree changed) or the runs fail (3 in a row without CHECK ok) or score.py crashed, 2 = round 0 failed its checks.
# Env: OUT (default ab, relative to this folder), KINDS (default jvm; "jvm,native" or "jvm native" adds the native wheel), NROUNDS, MAXR (a given NROUNDS also caps the top-up unless MAXR is given: dry runs), CPUS (default 6,7; dry runs 14,15), NIGHT_DRY=1 (no gates, no cool-down),
# NIGHT_LOCK (dry runs: a throwaway), DOCS_N / SLICE (dry runs: smaller shapes; real default 500000 / 100000).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1; . "$H/../laptop-night-queue-20261022/night_lib.sh"
export NIGHT_DEADLINE=${NIGHT_DEADLINE:-$(( $(date +%s) + 43200 ))}
N=${NROUNDS:-12}; MAX=${MAXR:-${NROUNDS:-30}}; [ "$MAX" -lt "$N" ] && MAX=$N; KINDS=${KINDS:-jvm}; KINDS=${KINDS//,/ }; case " $KINDS " in *" native "*) echo "run_ab.sh: the native arm is retired at the 2026-11-03 pin (env.sh): re-pin native with a CI native wheel first: stop"; exit 1;; esac   # jvm only by default: the native wheel runs no Python GC inside insert_many (README, step 1); KINDS=jvm,native adds it
CPUS=${CPUS:-6,7}; T0=${CPUS%,*}; T1=${CPUS#*,}; export CPUS; export CS_FROM_RUN_AB=1   # run_one.sh refuses cores 6,7 without it
O=${OUT:-ab}; case $O in /*) ;; *) O=$H/$O;; esac; D=$O/ab; mkdir -p "$D" "$WORK"
nice -n 19 bash "$H/prep.sh" || exit 1
( cd "$H" && nice -n 19 sha256sum -c --quiet SHA256SUMS ) || { echo "pinned file changed: stop"; exit 1; }
printf 'jvm wheel %s\n  sha256 %s, trees A %s C %s\nnative wheel %s\n  sha256 %s, trees A %s C %s\njvm heap %s; native isolate args %s\narms: A default, B gc.disable() around insert_many (driver), C patched insert_many (library-side pause), Z default again (A/A)\npython %s, numpy %s, JPype1 %s\ncpus %s; %s; %s; rounds %s cap %s; shapes DOCS_N=%s SLICE=%s; deadline %s; started %s\n' \
  "$JVM_WHEEL" "$SHA_JVM" "$TREE_SHA_jvm_A" "$TREE_SHA_jvm_C" "$NATIVE_WHEEL" "$SHA_NATIVE" "$TREE_SHA_native_A" "$TREE_SHA_native_C" "$JVM_HEAP" "$ISOLATE_ARGS" "$PYV" "$NP" "$JP" "$CPUS" "$(uname -r)" \
  "$(grep -m1 'model name' /proc/cpuinfo)" "$N" "$MAX" "${DOCS_N:-500000}" "${SLICE:-100000}" "$(date -d @"$NIGHT_DEADLINE" '+%F %T')" "$(date '+%F %T')" > "$O/arms.txt"
cat "$H/SHA256SUMS" >> "$O/arms.txt"
thr() { echo $(( $(cat /sys/devices/system/cpu/cpu$T0/thermal_throttle/core_throttle_total_time_ms) + $(cat /sys/devices/system/cpu/cpu$T1/thermal_throttle/core_throttle_total_time_ms) )); }
temp() { night_temp_c || echo 0; }   # by thermal-zone TYPE (night_lib.sh)
ARMS=ABCZ
perm() { local a=$1 k=$2 s r; s=$(( (k / 2) % ${#a} )); r="${a:s}${a:0:s}"; [ $((k % 2)) = 1 ] && r=$(printf '%s' "$r" | rev); echo "$r"; }
timed_done() { local kd=$1 k=$2 a n=0; for a in $(echo "$ARMS" | grep -o .); do [ -s "$D/$kd.$a.$k.txt" ] && [ -s "$D/$kd.$a.$k.meta" ] && n=$((n + 1)); done; [ "$n" = "${#ARMS}" ]; }
drop_unit() { local kd=$1 k=$2 a; for a in $(echo "$ARMS" | grep -o .); do rm -f "${D:?}/$kd.$a.$k.txt" "${D:?}/$kd.$a.$k.meta"; done; }
sweep() { local f p kd k; for f in "$D"/*.txt "$D"/*.meta; do [ -e "$f" ] || continue; p=$(basename "${f%.*}"); kd=${p%%.*}; k=${p##*.}
  timed_done "$kd" "$k" || { echo "$(date +%T) unit $kd round $k incomplete from an earlier start: deleted"; drop_unit "$kd" "$k"; }; done; }
last_round() { local f k m=-1 p; for f in "$D"/*.meta; do [ -e "$f" ] || continue; p=$(basename "${f%.meta}"); k=${p##*.}; [ "$k" -gt "$m" ] && m=$k; done; echo "$m"; }
analyse() { # ab.py figures, ab-score.md, ab.txt, weak.txt; under the lock when it is free (the queue may be timing), at low priority
  if night_take; then nice -n 19 python3 -I "$H/score.py" "$O" > "$O/score.out" 2>&1; SCORE_RC=$?; night_release; else nice -n 19 python3 -I "$H/score.py" "$O" > "$O/score.out" 2>&1; SCORE_RC=$?; fi; }
FAILS=0; SCORE_RC=0
timed() { # kind arm k: 0 done, 1 night_arm_gate gave up (drop the unit); exits 1 after three runs in a row without CHECK ok
  local kd=$1 arm=$2 k=$3 f=$D/$1.$2.$3 t0 p0 m0
  [ -s "$f.txt" ] && [ -s "$f.meta" ] && return 0
  night_arm_gate || return 1
  p0=$(temp); m0=$(thr); t0=$(date +%s.%N)
  "$H/run_one.sh" "$kd" "$arm" > "$f.txt" 2>&1
  echo "{\"t0\": $t0, \"t1\": $(date +%s.%N), \"pkg_c\": $p0, \"throttle_ms\": $(( $(thr) - m0 ))}" > "$f.meta"
  if grep -a -q "^CHECK ok docs" "$f.txt"; then FAILS=0; else FAILS=$((FAILS + 1)); echo "$(date +%T) $kd $arm round $k: no CHECK ok ($FAILS in a row; see $f.txt)"; fi
  echo "$(date +%T) $kd $arm round $k done"
  [ "$FAILS" -ge 3 ] && { echo "3 runs in a row without CHECK ok: stop; outputs in $D"; night_release; exit 1; }
  return 0; }
unit() { # kind k
  local kd=$1 k=$2 a
  timed_done "$kd" "$k" && return 0
  night_take || { echo "$(date +%T) deadline: $kd round $k not started"; analyse; exit 75; }
  for a in $(perm "$ARMS" "$k" | grep -o .); do
    timed "$kd" "$a" "$k" || { night_release; drop_unit "$kd" "$k"; echo "$(date +%T) $kd round $k dropped (deadline + 30 min)"; analyse; exit 75; }
  done
  night_release
  if [ "$k" = 0 ]; then for a in $(echo "$ARMS" | grep -o .); do grep -a -q "^CHECK ok docs" "$D/$kd.$a.0.txt" || { echo "$(date +%T) round 0 failed its checks ($kd $a)"; exit 2; }; done; fi; }
round() { local kd; for kd in $KINDS; do unit "$kd" "$1"; done; }
sweep
for k in $(seq 0 "$N"); do round "$k"; done
while :; do
  analyse; [ $SCORE_RC = 0 ] && break
  [ $SCORE_RC = 3 ] || { echo "score.py failed (rc $SCORE_RC): see $O/score.out"; exit 1; }
  a=$(last_round); [ "$a" -ge "$MAX" ] && break
  for k in $((a + 1)) $((a + 2)); do [ "$k" -le "$MAX" ] && round "$k"; done
done
echo "rounds 0..$(last_round); weak list ($O/weak.txt):"; cat "$O/weak.txt"; grep -E "^==|clean pairs|VERDICT|median" "$O/ab.txt"; echo ALLDONE
