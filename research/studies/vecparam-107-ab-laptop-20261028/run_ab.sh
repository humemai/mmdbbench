#!/usr/bin/env bash
# REMOVE WHEN: the vecparam-107-ab-laptop study (README in this folder) is finished and its verdict is on ArcadeData/arcadedb-python#107.
# run_ab.sh (timed): the query vector of vectorNeighbors as a list / float64 array / float32 array on the JVM and native CI wheels, 100,000 x 1536-d and x 256-d, arm A = base wheel (main 40ce107), arm B = PR #107 head wheel.
# Protocol = ../find-nearest-load-k-ab-laptop-20261026/run_ab.sh (night_lib gates): ONE UNIT = one (kind, dim, form) of one round, its 2 arms, under ONE hold of the shared timed lock (night_take/night_release); night_arm_gate before every timed arm;
# arm order = "AB" rotated by (round / 2) places and REVERSED on odd rounds (ABBA: AB BA BA AB ...); round 0 dropped by ab.py (warm-up); tools/ab.py --noise (score.py); rounds 0..NROUNDS (12), then +2 until every gating figure has >= 10 clean pairs and the controls are clean, at most round MAXR (30).
# No unit starts after $NIGHT_DEADLINE; a unit that cannot finish by DEADLINE + 30 min is deleted whole and the script exits 75; at every start an incomplete unit is deleted.
# Exit 0 = ALLDONE (ab-score.md says whether it is weak at the cap), 75 = paused, 1 = refused (a pinned file/wheel/database changed, prep.sh failed, 3 runs in a row without CHECK ok, score.py crashed).
# Env: OUT (default ab, relative to this folder), NROUNDS, MAXR (a given NROUNDS also caps the top-up unless MAXR is given: dry runs), CPUS (default 6,7; dry runs 14,15), NIGHT_DRY=1, NIGHT_LOCK (dry runs), SCALE, EXTRA_JVM, EXTRA_NATIVE (dry runs), UNITS_ONLY="u1 u2" (dry runs: a subset).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1; . "$H/../laptop-night-queue-20261022/night_lib.sh"
export NIGHT_DEADLINE=${NIGHT_DEADLINE:-$(( $(date +%s) + 43200 ))}
N=${NROUNDS:-12}; MAX=${MAXR:-${NROUNDS:-30}}; [ "$MAX" -lt "$N" ] && MAX=$N
CPUS=${CPUS:-6,7}; T0=${CPUS%,*}; T1=${CPUS#*,}; export CPUS; export CS_FROM_RUN_AB=1
O=${OUT:-ab}; case $O in /*) ;; *) O=$H/$O;; esac; D=$O/ab; mkdir -p "$D" "$WORK"
ID="jvm $SHA_JVM_BASE $SHA_JVM_HEAD native $SHA_NATIVE_BASE $SHA_NATIVE_HEAD $(cat "$H/db.pins" 2> /dev/null | tr '\n' ' ')"
if [ -s "$O/wheel.txt" ] && [ "$(cat "$O/wheel.txt")" != "$ID" ]; then echo "$O was started on other wheels/databases: stop (use another OUT)"; exit 1; fi
nice -n 19 bash "$H/prep.sh" || exit 1
( cd "$H" && nice -n 19 sha256sum -c --quiet SHA256SUMS ) || { echo "pinned file changed: stop"; exit 1; }
echo "$ID" > "$O/wheel.txt"
printf 'wheels (CI, linux x86_64, py3-none manylinux_2_28; each in its own uv project, uv run --frozen --offline): %s\n  jvm base %s\n  jvm head %s\n  native base %s\n  native head %s\narms: A = base (main 40ce107), B = PR #107 head e4840cc; units %s\n%s\nSCALE %s; EXTRA_JVM %s; EXTRA_NATIVE %s\ncpus %s; %s; %s; rounds %s cap %s; deadline %s; started %s\n' \
  "$WHEELS_NOTE" "$SHA_JVM_BASE" "$SHA_JVM_HEAD" "$SHA_NATIVE_BASE" "$SHA_NATIVE_HEAD" "$(echo $UNITS | wc -w)" "$HEAP_NOTE" "${SCALE:-1}" "${EXTRA_JVM:-none}" "${EXTRA_NATIVE:-none}" "$CPUS" "$(uname -r)" \
  "$(grep -m1 'model name' /proc/cpuinfo)" "$N" "$MAX" "$(date -d @"$NIGHT_DEADLINE" '+%F %T')" "$(date '+%F %T')" > "$O/arms.txt"
cat "$H/SHA256SUMS" >> "$O/arms.txt"
thr() { echo $(( $(cat /sys/devices/system/cpu/cpu$T0/thermal_throttle/core_throttle_total_time_ms) + $(cat /sys/devices/system/cpu/cpu$T1/thermal_throttle/core_throttle_total_time_ms) )); }
temp() { night_temp_c || echo 0; }
KINDS="${UNITS_ONLY:-$UNITS}"; ARMS=AB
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
