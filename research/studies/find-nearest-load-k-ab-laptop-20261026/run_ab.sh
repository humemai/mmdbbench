#!/usr/bin/env bash
# REMOVE WHEN: the find-nearest-load-k-ab-laptop study (README in this folder) is finished and its verdict is posted on ArcadeData/arcadedb-python#51.
# run_ab.sh (timed): VectorIndex.find_nearest on the screen's cells (sift128-100000, dbpedia-openai3-1536-100000) at k = 10 and 100 over types with 1, 4 and the default number of buckets; arms A = main at the merge-base of #51, B = #51 head, Z = A again (A/A control).
# Protocol = ../insert-many-temporal-ab-laptop-20261025/run_ab.sh (night_lib gates): ONE UNIT = one cell of one round, its 3 arms, under ONE hold of the shared timed lock (night_take/night_release); night_arm_gate before every timed arm;
# arm order = "ABZ" rotated by (round / 2) places and REVERSED on odd rounds (ABBA); round 0 dropped by ab.py (warm-up); tools/ab.py --noise (score.py); rounds 0..NROUNDS (12), then +2 until every gating figure has >= 10 clean pairs and a 95% CI
# width <= 0.10 and the controls are clean, at most round MAXR (30). No unit starts after $NIGHT_DEADLINE; a unit that cannot finish by DEADLINE + 30 min is deleted whole and the script exits 75; at every start an incomplete unit is deleted.
# Exit 0 = ALLDONE (ab-score.md says whether it is weak at the cap), 75 = paused, 1 = refused (a pinned file/tree/wheel changed, prep.sh failed its identity or correctness differential, 3 runs in a row without CHECK ok, score.py crashed).
# Env: OUT (default ab, relative to this folder), NROUNDS, MAXR (a given NROUNDS also caps the top-up unless MAXR is given: dry runs), CPUS (default 6,7; dry runs 14,15), NIGHT_DRY=1, NIGHT_LOCK (dry runs), SCALE and EXTRA_JVM (dry runs: smaller shapes, equal heaps).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1; . "$H/../laptop-night-queue-20261022/night_lib.sh"
export NIGHT_DEADLINE=${NIGHT_DEADLINE:-$(( $(date +%s) + 43200 ))}
N=${NROUNDS:-12}; MAX=${MAXR:-${NROUNDS:-30}}; [ "$MAX" -lt "$N" ] && MAX=$N
CPUS=${CPUS:-6,7}; T0=${CPUS%,*}; T1=${CPUS#*,}; export CPUS; export CS_FROM_RUN_AB=1
O=${OUT:-ab}; case $O in /*) ;; *) O=$H/$O;; esac; D=$O/ab; mkdir -p "$D" "$WORK"
[ -n "$SHA_WHEEL_A" ] && [ -n "$SHA_WHEEL_B" ] || { echo "wheels are not pinned: wheels.sh A and B first"; exit 1; }
ID="A $SHA_WHEEL_A B $SHA_WHEEL_B $WANT_TREE_A $WANT_TREE_B"
if [ -s "$O/wheel.txt" ] && [ "$(cat "$O/wheel.txt")" != "$ID" ]; then echo "$O was started on other wheels/trees: stop (use another OUT)"; exit 1; fi
nice -n 19 bash "$H/prep.sh" || exit 1
( cd "$H" && nice -n 19 sha256sum -c --quiet SHA256SUMS ) || { echo "pinned file changed: stop"; exit 1; }
echo "$ID" > "$O/wheel.txt"
printf 'wheel A (main %s, merge-base of #51) %s\n  sha256 %s tree %s\nwheel B (#51 head %s) %s\n  sha256 %s tree %s\nsame engine jars in both (CI run %s artifact arcadedb-jars); %s\narms: A as at the merge-base, B = #51 head, Z = A again (A/A)\npython %s, numpy %s, jpype1 %s; SCALE %s; EXTRA_JVM %s\ncpus %s; %s; %s; rounds %s cap %s; deadline %s; started %s\n' \
  "$SHA_BASE" "$WHEEL_A_NAME" "$SHA_WHEEL_A" "$WANT_TREE_A" "$SHA_HEAD" "$WHEEL_B_NAME" "$SHA_WHEEL_B" "$WANT_TREE_B" "$RUN_JARS" "$HEAP_NOTE" "$PYV" "$NP" "$JP" "${SCALE:-1}" "${EXTRA_JVM:-none}" "$CPUS" "$(uname -r)" \
  "$(grep -m1 'model name' /proc/cpuinfo)" "$N" "$MAX" "$(date -d @"$NIGHT_DEADLINE" '+%F %T')" "$(date '+%F %T')" > "$O/arms.txt"
cat "$H/SHA256SUMS" >> "$O/arms.txt"
thr() { echo $(( $(cat /sys/devices/system/cpu/cpu$T0/thermal_throttle/core_throttle_total_time_ms) + $(cat /sys/devices/system/cpu/cpu$T1/thermal_throttle/core_throttle_total_time_ms) )); }
temp() { night_temp_c || echo 0; }
KINDS="$CELLS"; ARMS=ABZ
perm() { local a=$1 k=$2 s r; s=$(( (k / 2) % ${#a} )); r="${a:s}${a:0:s}"; [ $((k % 2)) = 1 ] && r=$(printf '%s' "$r" | rev); echo "$r"; }
timed_done() { local wl=$1 k=$2 a n=0; for a in $(echo $ARMS | grep -o .); do [ -s "$D/$wl.$a.$k.txt" ] && [ -s "$D/$wl.$a.$k.meta" ] && n=$((n + 1)); done; [ "$n" = "${#ARMS}" ]; }
drop_unit() { local wl=$1 k=$2 a; for a in $(echo $ARMS | grep -o .); do rm -f "${D:?}/$wl.$a.$k.txt" "${D:?}/$wl.$a.$k.meta"; done; }
sweep() { local f p wl k; for f in "$D"/*.txt "$D"/*.meta; do [ -e "$f" ] || continue; p=$(basename "${f%.*}"); wl=${p%%.*}; k=${p##*.}
  timed_done "$wl" "$k" || { echo "$(date +%T) unit $wl round $k incomplete from an earlier start: deleted"; drop_unit "$wl" "$k"; }; done; }
last_round() { local f k m=-1 p; for f in "$D"/*.meta; do [ -e "$f" ] || continue; p=$(basename "${f%.meta}"); k=${p##*.}; [ "$k" -gt "$m" ] && m=$k; done; echo "$m"; }
analyse() { if night_take; then nice -n 19 python3 -I "$H/score.py" "$O" > "$O/score.out" 2>&1; SCORE_RC=$?; night_release; else nice -n 19 python3 -I "$H/score.py" "$O" > "$O/score.out" 2>&1; SCORE_RC=$?; fi; }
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
round() { local wl; for wl in $KINDS; do unit "$wl" "$1"; done; }
sweep
for k in $(seq 0 "$N"); do round "$k"; done
while :; do
  analyse; [ $SCORE_RC = 0 ] && break
  [ $SCORE_RC = 3 ] || { echo "score.py failed (rc $SCORE_RC): see $O/score.out"; exit 1; }
  a=$(last_round); [ "$a" -ge "$MAX" ] && break
  for k in $((a + 1)) $((a + 2)); do [ "$k" -le "$MAX" ] && round "$k"; done
done
echo "rounds 0..$(last_round); weak list ($O/weak.txt):"; cat "$O/weak.txt"; grep -E "^==|clean pairs|VERDICT|median" "$O/ab.txt"; echo ALLDONE
