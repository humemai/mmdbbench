#!/usr/bin/env bash
# REMOVE WHEN: the native-xms-ab-laptop study (README in this folder) is finished and its figures are in the report / DECISIONS.
# run_ab.sh: STAGE B (timed) of the native heap-sizing search on the published dev1 wheel: A = the default (no isolate args: GraalVM defaults), B and C = the candidates stage A picked (stage-a/candidates.txt, select.py). Small data (probe.py cold/oltp/sql/graph) and large data (large.py, docs + graph).
# Refuses (exit 1) until stage-a/candidates.txt exists (chain.sh runs stage A first); a candidates file with NONE ends with ALLDONE and no run. With one candidate the study has two arms (AB), with none no timed run.
# Protocol of ../native-ab-laptop-20261022/run_ab.sh, generalised to two or three arms and to one UNIT = one workload for all three arms (so a noisy stretch drops one workload's pair, not the whole round):
#   unit order inside a round: the 5 workloads in env.sh order; arm order inside a unit = one of the 6 permutations of A B C (two arms: AB, BA), perm index (k + 2*workload index) % 6 (% 2), so over 6 rounds every arm holds every position once per workload (round 0 is dropped by ab.py);
#   each UNIT holds the shared timed lock (night_lib.sh night_take/night_release); night_gate before every timed process; ab.py --noise ~/build-scratch/laptop_noise.jsonl per figure and pair (BvA, CvA, CvB; to_jsonl.py);
#   SIDECARS (untimed, inside the unit's lock hold, after its timed runs): the same process with -XX:+PrintGC for GC counts and share (gcsum.py) -> $OUT/side/<workload>.<arm>.<k>.gc. Small workloads in rounds < SIDE_SMALL (default 3), large in rounds < SIDE_LARGE (default 2).
#   rounds 0..NROUNDS (default 12), then +2 rounds while the fewest clean pairs over the BvA and CvA figures is < 10, at most MAXR (default 20).
# Deadline: $OUT/deadline (epoch seconds; created at the first start from $NIGHT_DEADLINE, else tomorrow 01:30 KST): no unit starts after it; a unit that cannot finish by DEADLINE + 30 min (night_gate gave up) is deleted whole and the script exits 75 (start it again).
# At every start a unit with only some of its three runs finished is deleted too. Exit 0 = ALLDONE, 75 = paused at the deadline, 1 = refused (wheel hash) or 3 runs in a row without their CHECK line, 2 = round 0 failed its checks.
# Env: OUT (default ./ab), NROUNDS, MAXR, SIDE_SMALL, SIDE_LARGE, WORKLOADS_RUN (default all five; dry runs), CPUS (default 6,7; dry runs 14,15), NIGHT_DRY=1 (no gates), NIGHT_LOCK (dry runs: a throwaway), LARGE_ND/NV/NE, XMX_SMALL/XMX_LARGE.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"; . "$H/../laptop-night-queue-20261022/night_lib.sh"
N=${NROUNDS:-12}; MAX=${MAXR:-20}; [ "$MAX" -lt "$N" ] && MAX=$N; SS=${SIDE_SMALL:-3}; SL=${SIDE_LARGE:-2}
O=${OUT:-$H/ab}; case $O in /*) ;; *) O=$H/$O;; esac; mkdir -p "$O/side" "$WORK0"; TOOLS=$H/../../tools; CPUS=${CPUS:-6,7}; T0=${CPUS%,*}; T1=${CPUS#*,}; NOISE=${NOISE:-$HOME/build-scratch/laptop_noise.jsonl}
# 2026-10-23 (DECISIONS #209): a NIGHT_DEADLINE in the environment (the queue's rolling deadline) wins and is stored; the stored file or tomorrow 01:30 apply only to a by-hand start without one.
if [ -n "${NIGHT_DEADLINE:-}" ]; then echo "$NIGHT_DEADLINE" > "$O/deadline"; else [ -s "$O/deadline" ] || date -d 'tomorrow 01:30' +%s > "$O/deadline"; fi
export NIGHT_DEADLINE=$(cat "$O/deadline")
[ -s "$CAND" ] || { echo "no $CAND: run stage A first (chain.sh)"; exit 1; }
grep -q "^NONE" "$CAND" && { echo "stage A found no candidate: stage B not run"; echo ALLDONE; exit 0; }
ARMS=A$(cut -f1 "$CAND" | tr -d "\n"); NA=${#ARMS}
( cd "$H" && nice -n 19 sha256sum -c --quiet SHA256SUMS ) || { echo "pinned file changed: stop"; exit 1; }
[ "$(sha256sum "$WHEEL" | cut -d' ' -f1)" = "$WANT_SHA" ] || { echo "wheel hash differs from $WANT_SHA: stop"; exit 1; }
[ -d "$NAT/arcadedb_native" ] || { mkdir -p "$NAT"; unzip -q -o "$WHEEL" -d "$NAT" || exit 1; }
printf 'wheel %s\nsha256 %s\nA: no isolate args (GraalVM defaults); candidates (stage-a/candidates.txt):\n%s\nlarge workload: %s docs, %s vertices, %s edges (large.py)\npython %s, numpy %s\ncpus %s; %s; %s; rounds %s cap %s; sidecars small <%s large <%s; deadline %s\n' \
  "$WHEEL" "$WANT_SHA" "$(cat "$CAND")" "$LARGE_ND" "$LARGE_NV" "$LARGE_NE" "$("$PY" -c 'import sys; print(sys.version.split()[0])')" "$("$PY" -c 'import numpy; print(numpy.__version__)')" \
  "$CPUS" "$(uname -r)" "$(grep -m1 'model name' /proc/cpuinfo)" "$N" "$MAX" "$SS" "$SL" "$(date -d @"$NIGHT_DEADLINE" '+%F %T')" > "$O/arms.txt"; cat "$H/SHA256SUMS" >> "$O/arms.txt"
export LARGE_ND LARGE_NV LARGE_NE
thr() { echo $(( $(cat /sys/devices/system/cpu/cpu$T0/thermal_throttle/core_throttle_total_time_ms) + $(cat /sys/devices/system/cpu/cpu$T1/thermal_throttle/core_throttle_total_time_ms) )); }
temp() { echo $(( $(cat /sys/class/thermal/thermal_zone7/temp) / 1000 )); }
PERMS=(ABC ACB BAC BCA CAB CBA); [ "$NA" = 2 ] && PERMS=(AB BA); WLS=(${WORKLOADS_RUN:-$WORKLOADS})
unit_files() { ls "${O:?}/$1".[ABC]."$2".meta 2>/dev/null | wc -l; }
drop_unit() { rm -f "${O:?}/${1:?}".[ABC]."${2:?}".txt "${O:?}/${1:?}".[ABC]."${2:?}".meta; }
sweep() { local f p wl k; for f in "$O"/*.meta; do [ -e "$f" ] || continue; p=$(basename "$f" .meta); wl=${p%%.*}; k=${p##*.}
  [ "$(unit_files "$wl" "$k")" = "$NA" ] || { echo "$(date +%T) unit $wl round $k incomplete from an earlier start: deleted"; drop_unit "$wl" "$k"; }; done; }
analyse() { python3 "$H/to_jsonl.py" "$O"; : > "$O/ab.txt"
  for j in "$O"/fig-*.jsonl; do [ -e "$j" ] || continue; f=$(basename "$j" .jsonl)
    { echo "== $f"; python3 "$TOOLS/ab.py" "$j" --noise "$NOISE" 2>&1; } >> "$O/ab.txt"; done; }
min_clean() { awk '/^==/{n++; skip=($2 ~ /^fig-CvB-/)} /^clean pairs/{ if (!skip) { gsub(",","",$3); if (m=="" || $3+0<m) m=$3+0 } } END{print (n? (m==""?0:m) : 0)}' "$O/ab.txt"; }
FAILS=0
sidewant() { local wl=$1 k=$2 lim=$SS; [ "$wl" = large ] && lim=$SL; [ "$k" -lt "$lim" ] && echo 1; }
timed() { local wl=$1 arm=$2 k=$3 f=$O/$1.$2.$3 t0 p0 m0 rc; [ -s "$f.txt" ] && [ -s "$f.meta" ] && return 0
  t0=$(date +%s.%N); p0=$(temp); m0=$(thr); CPUS=$CPUS "$H/run_one.sh" "$arm" "$wl" > "$f.txt"; rc=$?; [ $rc = 3 ] && return 1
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
