#!/usr/bin/env bash
# REMOVE WHEN: the jvm-flags-ab-laptop study (README in this folder) is finished and its verdicts are in DECISIONS / the bindings docs.
# run_ab.sh (timed): four configurations of the JVM wheel's JVM (env.sh): A = wheel defaults (G1, compact object headers ON), B = A with -XX:-UseCompactObjectHeaders, C = A with -XX:+UseParallelGC, Z = A again (the A/A control). One run = one fresh process of mix.py.
# Protocol of ../native-maxheap50-ab-laptop-20261025/run_ab.sh with four arms: one ROUND = all arms inside ONE hold of the shared timed lock (night_lib.sh night_take/night_release); arm order even rounds A B C Z, odd rounds Z C B A (round 0 dropped by ab.py);
#   night_arm_gate before every timed arm (the later arms of a hold wait until the package is within 2 C of the first arm's start temperature, at most NIGHT_COOL_CAP_S); ab.py --noise ~/build-scratch/laptop_noise.jsonl per comparison and figure (to_jsonl.py: fig-AvB, fig-CvA, fig-ZvA).
#   SIDECARS (untimed, inside the round's lock hold, after its timed runs): the same process with -Xlog:gc:file=... for GC counts, pause time and GC share (gcsum.py) -> $OUT/side/mix.<arm>.<k>.gc, in rounds < SIDE_ROUNDS (default 2). Secondary figure, no interval.
#   rounds 0..NROUNDS (default 12), then +2 rounds while the fewest clean pairs over all figures and comparisons is < 10, at most MAXR (default 20).
# Deadline: $OUT/deadline (epoch seconds; the queue's NIGHT_DEADLINE wins and is stored; by hand without one: tomorrow 01:30 KST): no round starts after it; a round that cannot finish by DEADLINE + 30 min (night_gate gave up) is deleted whole and the script exits 75 (start it again).
# At every start a round with only some of its arms finished is deleted too. Exit 0 = ALLDONE, 75 = paused at the deadline, 1 = refused (pinned file or wheel hash) or 3 runs in a row without CHECK ok, 2 = round 0 failed its checks, 4 = a RESULT row carries another cfg= than its arm intends.
# Env: OUT (default ./ab), NROUNDS, MAXR, SIDE_ROUNDS, ARMS_RUN (default "A B C Z"; dry runs add D = ZGC), CPUS (default 6,7; dry runs 14,15), NIGHT_DRY=1 (no gates), NIGHT_LOCK (dry runs: a throwaway), MIX_* sizes (env.sh).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"; . "$H/../laptop-night-queue-20261022/night_lib.sh"
N=${NROUNDS:-12}; MAX=${MAXR:-20}; [ "$MAX" -lt "$N" ] && MAX=$N; SS=${SIDE_ROUNDS:-2}
O=${OUT:-$H/ab}; case $O in /*) ;; *) O=$H/$O;; esac; mkdir -p "$O/side" "$WORK0"; TOOLS=$H/../../tools; CPUS=${CPUS:-6,7}; T0=${CPUS%,*}; T1=${CPUS#*,}; NOISE=${NOISE:-$HOME/build-scratch/laptop_noise.jsonl}
if [ -n "${NIGHT_DEADLINE:-}" ]; then echo "$NIGHT_DEADLINE" > "$O/deadline"; else [ -s "$O/deadline" ] || date -d 'tomorrow 01:30' +%s > "$O/deadline"; fi
export NIGHT_DEADLINE=$(cat "$O/deadline")
AR=(${ARMS_RUN:-$ARMS_ALL}); NA=${#AR[@]}
( cd "$H" && nice -n 19 sha256sum -c --quiet SHA256SUMS ) || { echo "pinned file changed: stop"; exit 1; }
[ "$(sha256sum "$WHEEL" | cut -d' ' -f1)" = "$WANT_SHA" ] || { echo "wheel hash differs from $WANT_SHA: stop"; exit 1; }
{ echo "wheel $WHEEL"; echo "sha256 $WANT_SHA"; for a in "${AR[@]}"; do echo "arm $a: ARCADEDB_JVM_ARGS='$(arm_args "$a")' expected cfg=$(arm_cfg "$a")"; done
  echo "sizes: docs $MIX_ND, vectors $MIX_NVEC x 128, graph $MIX_NV vertices $MIX_NE edges"; echo "cpus $CPUS; $(uname -r); $(grep -m1 'model name' /proc/cpuinfo)"
  echo "rounds $N cap $MAX; sidecar rounds < $SS; deadline $(date -d @"$NIGHT_DEADLINE" '+%F %T')"; cat "$H/SHA256SUMS"; } > "$O/arms.txt"
thr() { echo $(( $(cat /sys/devices/system/cpu/cpu$T0/thermal_throttle/core_throttle_total_time_ms) + $(cat /sys/devices/system/cpu/cpu$T1/thermal_throttle/core_throttle_total_time_ms) )); }
temp() { night_temp_c || echo 0; }   # by thermal-zone TYPE (night_lib.sh)
order() { local k=$1 a; if [ $((k % 2)) = 0 ]; then echo "${AR[@]}"; else for ((i = NA - 1; i >= 0; i--)); do printf '%s ' "${AR[$i]}"; done; echo; fi; }
unit_files() { ls "${O:?}"/mix.[A-Z]."$1".meta 2>/dev/null | wc -l; }
drop_unit() { rm -f "${O:?}"/mix.[A-Z]."${1:?}".txt "${O:?}"/mix.[A-Z]."${1:?}".meta; }
sweep() { local f p k; for f in "$O"/mix.*.meta; do [ -e "$f" ] || continue; p=$(basename "$f" .meta); k=${p##*.}
  [ "$(unit_files "$k")" = "$NA" ] || { echo "$(date +%T) round $k incomplete from an earlier start: deleted"; drop_unit "$k"; }; done; }
analyse() { python3 "$H/to_jsonl.py" "$O"; : > "$O/ab.txt"
  for j in "$O"/fig-*.jsonl; do [ -e "$j" ] || continue; f=$(basename "$j" .jsonl)
    { echo "== $f"; python3 "$TOOLS/ab.py" "$j" --noise "$NOISE" 2>&1; } >> "$O/ab.txt"; done; }
min_clean() { awk '/^==/{n++} /^clean pairs/{ gsub(",","",$3); if (m=="" || $3+0<m) m=$3+0 } END{print (n? (m==""?0:m) : 0)}' "$O/ab.txt"; }
FAILS=0
timed() { local arm=$1 k=$2 f=$O/mix.$1.$2 t0 p0 m0 rc want n bad
  [ -s "$f.txt" ] && [ -s "$f.meta" ] && return 0
  [ "${GATE:-1}" = 1 ] && { night_arm_gate || return 1; }
  t0=$(date +%s.%N); p0=$(temp); m0=$(thr); CPUS=$CPUS GATE=0 "$H/run_one.sh" "$arm" > "$f.txt"; rc=$?; [ $rc = 3 ] && return 1
  echo "{\"t0\": $t0, \"t1\": $(date +%s.%N), \"pkg_c\": $p0, \"throttle_ms\": $(( $(thr) - m0 ))}" > "$f.meta"
  want=$(arm_cfg "$arm"); n=$(grep -a -c '^RESULT ' "$f.txt"); bad=$(grep -a '^RESULT ' "$f.txt" | grep -a -v -c " cfg=$want\$")
  if [ "$n" -gt 0 ] && [ "$bad" -ne 0 ]; then echo "WRONG CONFIG: arm $arm wants cfg=$want: $(grep -a '^RESULT ' "$f.txt" | grep -a -v " cfg=$want\$" | head -1)"; night_release; exit 4; fi
  if grep -a -q "^CHECK ok mix" "$f.txt"; then FAILS=0; else FAILS=$((FAILS + 1)); echo "$(date +%T) $arm round $k: no CHECK ok ($FAILS in a row)"; fi
  echo "$(date +%T) $arm round $k done"; [ "$FAILS" -ge 3 ] && { echo "3 runs in a row without CHECK ok: stop"; night_release; exit 1; }; return 0; }
side() { local arm=$1 k=$2 f=$O/side/mix.$1.$2.gc; [ -s "$f" ] && return 0
  CPUS=$CPUS GATE=0 SIDE_LOG=$WORK0/side-logs/mix.$arm.$k.gclog "$H/run_one.sh" "$arm" side 2> /dev/null | grep -a "^GCSUM " | sed 's/^GCSUM //' > "$f.tmp"; if [ -s "$f.tmp" ]; then mv "$f.tmp" "$f"; else rm -f "${f:?}.tmp"; fi; }
round() { local k=$1 a have
  if [ "$(unit_files "$k")" = "$NA" ]; then
    [ "$k" -ge "$SS" ] && return 0
    have=0; for a in "${AR[@]}"; do [ -s "$O/side/mix.$a.$k.gc" ] && have=$((have + 1)); done; [ "$have" = "$NA" ] && return 0
  fi
  night_take || { echo "$(date +%T) deadline: round $k not started"; exit 75; }
  for a in $(order "$k"); do timed "$a" "$k" || { night_release; drop_unit "$k"; echo "$(date +%T) round $k dropped (deadline + 30 min)"; analyse; exit 75; }; done
  if [ "$k" -lt "$SS" ]; then for a in $(order "$k"); do side "$a" "$k"; done; fi
  night_release
  if [ "$k" = 0 ]; then for a in "${AR[@]}"; do grep -a -q "^CHECK ok mix" "$O/mix.$a.0.txt" || { echo "$(date +%T) round 0 failed its checks (arm $a)"; exit 2; }; done; fi; }
sweep
for k in $(seq 0 "$N"); do round "$k"; done
analyse; k=$N
while [ "$k" -lt "$MAX" ]; do mc=$(min_clean); [ "${mc:-0}" -ge 10 ] && break; round $((k + 1)); [ "$((k + 2))" -le "$MAX" ] && round $((k + 2)); k=$((k + 2)); analyse; done
analyse; grep -E "^==|clean pairs|VERDICT|median|COLLISION" "$O/ab.txt" | grep -v "^collision check"; cat "$O/side.txt" 2> /dev/null; echo ALLDONE
