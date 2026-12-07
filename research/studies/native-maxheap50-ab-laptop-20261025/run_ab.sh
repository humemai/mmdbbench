#!/usr/bin/env bash
# REMOVE WHEN: the native-maxheap50-ab-laptop study (README in this folder) is finished and its figures are in the report / DECISIONS.
# run_ab.sh (timed): A = the native wheel's default (no isolate args: GraalVM max heap 80% of RAM), B = -XX:MaximumHeapSizePercent=50 (env.sh B_ARGS), on the published dev1 wheel. Small data (probe.py cold/oltp/sql/graph) and large data (large.py, docs + graph).
# Protocol of ../native-xms-ab-laptop-20261023/run_ab.sh with two arms: one UNIT = one workload for both arms, arm order inside a unit AB / BA by round (perm index (k + 2*workload index) % 2, round 0 dropped by ab.py);
#   each UNIT holds the shared timed lock (night_lib.sh night_take/night_release); night_gate before every timed process; ab.py --noise ~/build-scratch/laptop_noise.jsonl per figure (fig-BvA-*, to_jsonl.py; ratio = B/A, < 1 = 50% is lower = better);
#   SIDECARS (untimed, inside the unit's lock hold, after its timed runs): the same process with -XX:+PrintGC for GC counts and share (gcsum.py) -> $OUT/side/<workload>.<arm>.<k>.gc. Small workloads in rounds < SIDE_SMALL (default 2), large in rounds < SIDE_LARGE (default 1).
#   rounds 0..NROUNDS (default 12), then +2 rounds while the fewest clean pairs over the BvA figures is < 10, at most MAXR (default 20).
# Deadline: $OUT/deadline (epoch seconds; the queue's NIGHT_DEADLINE wins and is stored; by hand without one: tomorrow 01:30 KST): no unit starts after it; a unit that cannot finish by DEADLINE + 30 min (night_gate gave up) is deleted whole and the script exits 75 (start it again).
# At every start a unit with only some of its two runs finished is deleted too. Exit 0 = ALLDONE, 75 = paused at the deadline, 1 = refused (pinned file or wheel hash) or 3 runs in a row without their CHECK line, 2 = round 0 failed its checks.
# Env: OUT (default ./ab), NROUNDS, MAXR, SIDE_SMALL, SIDE_LARGE, WORKLOADS_RUN (default all five; dry runs), CPUS (default 6,7; dry runs 14,15), NIGHT_DRY=1 (no gates), NIGHT_LOCK (dry runs: a throwaway), LARGE_ND/NV/NE, B_ARGS.
# 2026-10-25 (DECISIONS #214): night_arm_gate (night_lib.sh) runs before every timed arm HERE (run_one.sh then runs with GATE=0): the second arm of a lock hold waits until the package is within 2 C of the first arm's start temperature
# (at most NIGHT_COOL_CAP_S, default 120 s, then it goes on and ab.py's 5 C start-temperature rule decides); pkg_c is read right after the gate.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"; . "$H/../laptop-night-queue-20261022/night_lib.sh"
N=${NROUNDS:-12}; MAX=${MAXR:-20}; [ "$MAX" -lt "$N" ] && MAX=$N; SS=${SIDE_SMALL:-2}; SL=${SIDE_LARGE:-1}
O=${OUT:-$H/ab}; case $O in /*) ;; *) O=$H/$O;; esac; mkdir -p "$O/side" "$WORK0"; TOOLS=$H/../../tools; CPUS=${CPUS:-6,7}; T0=${CPUS%,*}; T1=${CPUS#*,}; NOISE=${NOISE:-$HOME/build-scratch/laptop_noise.jsonl}
# 2026-10-23 (DECISIONS #209): a NIGHT_DEADLINE in the environment (the queue's rolling deadline) wins and is stored; the stored file or tomorrow 01:30 apply only to a by-hand start without one.
if [ -n "${NIGHT_DEADLINE:-}" ]; then echo "$NIGHT_DEADLINE" > "$O/deadline"; else [ -s "$O/deadline" ] || date -d 'tomorrow 01:30' +%s > "$O/deadline"; fi
export NIGHT_DEADLINE=$(cat "$O/deadline")
ARMS=AB; NA=2
( cd "$H" && nice -n 19 sha256sum -c --quiet SHA256SUMS ) || { echo "pinned file changed: stop"; exit 1; }
[ "$(sha256sum "$WHEEL" | cut -d' ' -f1)" = "$WANT_SHA" ] || { echo "wheel hash differs from $WANT_SHA: stop"; exit 1; }
[ -d "$NAT/arcadedb_native" ] || { mkdir -p "$NAT"; unzip -q -o "$WHEEL" -d "$NAT" || exit 1; }
printf 'wheel %s\nsha256 %s\nA: no isolate args (GraalVM defaults, max heap 80%% of RAM); B: %s\nlarge workload: %s docs, %s vertices, %s edges (large.py)\npython %s, numpy %s\ncpus %s; %s; %s; rounds %s cap %s; sidecars small <%s large <%s; deadline %s\n' \
  "$WHEEL" "$WANT_SHA" "$B_ARGS" "$LARGE_ND" "$LARGE_NV" "$LARGE_NE" "$("$PY" -c 'import sys; print(sys.version.split()[0])')" "$("$PY" -c 'import numpy; print(numpy.__version__)')" \
  "$CPUS" "$(uname -r)" "$(grep -m1 'model name' /proc/cpuinfo)" "$N" "$MAX" "$SS" "$SL" "$(date -d @"$NIGHT_DEADLINE" '+%F %T')" > "$O/arms.txt"; cat "$H/SHA256SUMS" >> "$O/arms.txt"
export LARGE_ND LARGE_NV LARGE_NE
thr() { echo $(( $(cat /sys/devices/system/cpu/cpu$T0/thermal_throttle/core_throttle_total_time_ms) + $(cat /sys/devices/system/cpu/cpu$T1/thermal_throttle/core_throttle_total_time_ms) )); }
temp() { night_temp_c || echo 0; }   # by thermal-zone TYPE (night_lib.sh)
PERMS=(AB BA); WLS=(${WORKLOADS_RUN:-$WORKLOADS})
unit_files() { ls "${O:?}/$1".[AB]."$2".meta 2>/dev/null | wc -l; }
drop_unit() { rm -f "${O:?}/${1:?}".[AB]."${2:?}".txt "${O:?}/${1:?}".[AB]."${2:?}".meta; }
sweep() { local f p wl k; for f in "$O"/*.meta; do [ -e "$f" ] || continue; p=$(basename "$f" .meta); wl=${p%%.*}; k=${p##*.}
  [ "$(unit_files "$wl" "$k")" = "$NA" ] || { echo "$(date +%T) unit $wl round $k incomplete from an earlier start: deleted"; drop_unit "$wl" "$k"; }; done; }
analyse() { python3 "$H/to_jsonl.py" "$O"; : > "$O/ab.txt"
  for j in "$O"/fig-*.jsonl; do [ -e "$j" ] || continue; f=$(basename "$j" .jsonl)
    { echo "== $f"; python3 "$TOOLS/ab.py" "$j" --noise "$NOISE" 2>&1; } >> "$O/ab.txt"; done; }
min_clean() { awk '/^==/{n++} /^clean pairs/{ gsub(",","",$3); if (m=="" || $3+0<m) m=$3+0 } END{print (n? (m==""?0:m) : 0)}' "$O/ab.txt"; }
FAILS=0
sidewant() { local wl=$1 k=$2 lim=$SS; [ "$wl" = large ] && lim=$SL; [ "$k" -lt "$lim" ] && echo 1; }
timed() { local wl=$1 arm=$2 k=$3 f=$O/$1.$2.$3 t0 p0 m0 rc; [ -s "$f.txt" ] && [ -s "$f.meta" ] && return 0
  [ "${GATE:-1}" = 1 ] && { night_arm_gate || return 1; }
  t0=$(date +%s.%N); p0=$(temp); m0=$(thr); CPUS=$CPUS GATE=0 "$H/run_one.sh" "$arm" "$wl" > "$f.txt"; rc=$?; [ $rc = 3 ] && return 1
  echo "{\"t0\": $t0, \"t1\": $(date +%s.%N), \"pkg_c\": $p0, \"throttle_ms\": $(( $(thr) - m0 ))}" > "$f.meta"
  if grep -a -q "^CHECK ok $wl" "$f.txt"; then FAILS=0; else FAILS=$((FAILS + 1)); echo "$(date +%T) $wl $arm round $k: no CHECK ok ($FAILS in a row)"; fi
  echo "$(date +%T) $wl $arm round $k done"; [ "$FAILS" -ge 3 ] && { echo "3 runs in a row without CHECK ok: stop"; night_release; exit 1; }; return 0; }
side() { local wl=$1 arm=$2 k=$3 f=$O/side/$1.$2.$3.gc; [ -s "$f" ] && return 0
  CPUS=$CPUS GATE=0 "$H/run_one.sh" "$arm" "$wl" side 2> /dev/null | grep -a "^GCSUM " | sed 's/^GCSUM //' > "$f.tmp"; if [ -s "$f.tmp" ]; then mv "$f.tmp" "$f"; else rm -f "${f:?}.tmp"; fi; }
unit() { local wl=$1 i=$2 k=$3 perm=${PERMS[$(( (k + 2 * i) % ${#PERMS[@]} ))]} a j
  if [ "$(unit_files "$wl" "$k")" = "$NA" ]; then
    [ -z "$(sidewant "$wl" "$k")" ] && return 0
    local have=0; for a in $(echo $ARMS | grep -o .); do [ -s "$O/side/$wl.$a.$k.gc" ] && have=$((have + 1)); done; [ "$have" = "$NA" ] && return 0
  fi
  night_take || { echo "$(date +%T) deadline: $wl round $k not started"; exit 75; }
  for j in $(seq 0 $((NA - 1))); do a=${perm:$j:1}; timed "$wl" "$a" "$k" || { night_release; drop_unit "$wl" "$k"; echo "$(date +%T) $wl round $k dropped (deadline + 30 min)"; analyse; exit 75; }; done
  if [ -n "$(sidewant "$wl" "$k")" ]; then for j in $(seq 0 $((NA - 1))); do a=${perm:$j:1}; side "$wl" "$a" "$k"; done; fi
  night_release
  if [ "$k" = 0 ]; then for a in $(echo $ARMS | grep -o .); do grep -a -q "^CHECK ok $wl" "$O/$wl.$a.0.txt" || { echo "$(date +%T) round 0 failed its checks ($wl $a)"; exit 2; }; done; fi; }
round() { local k=$1 i=0 wl; for wl in "${WLS[@]}"; do unit "$wl" "$i" "$k"; i=$((i + 1)); done; }
sweep
for k in $(seq 0 "$N"); do round $k; done
analyse; k=$N
while [ "$k" -lt "$MAX" ]; do mc=$(min_clean); [ "${mc:-0}" -ge 10 ] && break; round $((k + 1)); [ "$((k + 2))" -le "$MAX" ] && round $((k + 2)); k=$((k + 2)); analyse; done
analyse; grep -E "^==|clean pairs|VERDICT|median|COLLISION" "$O/ab.txt" | grep -v "^collision check"; echo ALLDONE
