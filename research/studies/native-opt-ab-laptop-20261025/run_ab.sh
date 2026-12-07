#!/usr/bin/env bash
# REMOVE WHEN: the native-opt-ab-laptop study (README in this folder) is finished and its verdict is folded into DECISIONS (native image -O level / -march).
# run_ab.sh (timed): five native images on the same Python tree (the published dev1 wheel) and the same isolate args: A shipped -O2/compat, B -O3/compat, C -O2/x86-64-v3, D -O3/x86-64-v3, Z = A/A control (local rebuild of the shipped
# recipe). Arms B and D are left out when their build log showed -O3 to be a no-op (img/<arm>/NOOP, README rule N). Workloads: warm (lookups, aggregation, two-hop Cypher, mixed reads; opt_ab.py) and ingest (bulk documents + graph).
# Protocol of ../native-commitsize-ab-laptop-20261025/run_ab.sh: ONE UNIT = one workload of one round, all its arms, under ONE hold of the shared timed lock (night_lib.sh night_take/night_release); night_arm_gate before every timed arm
# (night_gate, then the later arms cool to within 2 C of the first arm's start temperature, cap 120 s; DECISIONS #214); arm order in a unit = the arm string rotated by (k/2) places and REVERSED on odd rounds (every pair in both orders
# in each block of two rounds); round 0 dropped by ab.py (warm-up); tools/ab.py --noise per figure and pair (score.py, which also applies the README rule). No GC sidecars (the question is code quality, not GC volume).
# Stop rule (score.py): rounds 0..NROUNDS (default 12), then +2 rounds until score.py is not WEAK (every gating figure of every active arm has >= 10 clean pairs, primary CI width <= 0.10, A/A clean), at most round MAXR (default 30).
# Deadline: no unit starts after $NIGHT_DEADLINE (the queue's; by hand without one: now + 12 h); a unit that cannot finish by DEADLINE + 30 min is deleted whole and the script exits 75; an incomplete unit from an earlier start is deleted at start.
# Exit 0 = ALLDONE (ab-score.md says whether it is weak at the cap), 75 = paused, 1 = refused (img/READY missing, a pinned file or image changed, the OUT directory's arms changed), 3 runs in a row without CHECK ok, or score.py crashed, 2 = round 0 failed its checks.
# Env: OUT (default ab, relative to this folder), NROUNDS, MAXR (a given NROUNDS also caps the top-up unless MAXR is given: dry runs), CPUS (default 6,7; dry runs 14,15), NIGHT_DRY=1 (no gates, no cool-down), NIGHT_LOCK (dry runs: a throwaway),
# ARMS_OVERRIDE, DRY_SHIPPED_ONLY=1 (every arm runs the shipped image: dry runs only), A_FROM=Z (env.sh), WARM_* / DOCS_N / GRAPH_NV / GRAPH_NE (dry runs: smaller shapes).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1; . "$H/../laptop-night-queue-20261022/night_lib.sh"
export NIGHT_DEADLINE=${NIGHT_DEADLINE:-$(( $(date +%s) + 43200 ))}
N=${NROUNDS:-12}; MAX=${MAXR:-${NROUNDS:-30}}; [ "$MAX" -lt "$N" ] && MAX=$N
CPUS=${CPUS:-6,7}; T0=${CPUS%,*}; T1=${CPUS#*,}; export CPUS; export OPT_FROM_RUN_AB=1   # run_one.sh refuses cores 6,7 without it
[ -z "${DRY_SHIPPED_ONLY:-}" ] && [ ! -e "$IMG/READY" ] && { echo "$IMG/READY missing: the images are not built yet (start_stage1.sh)"; exit 1; }
ARMS=$(active_arms); O=${OUT:-ab}; case $O in /*) ;; *) O=$H/$O;; esac; D=$O/ab; mkdir -p "$D" "$WORK"
if [ -s "$O/arms.key" ] && [ "$(cat "$O/arms.key")" != "$ARMS ${A_FROM:-A}" ]; then echo "$O was started with arms '$(cat "$O/arms.key")', now '$ARMS ${A_FROM:-A}': stop (use another OUT)"; exit 1; fi
nice -n 19 bash "$H/prep.sh" || exit 1
( cd "$H" && nice -n 19 sha256sum -c --quiet SHA256SUMS ) || { echo "pinned file changed: stop"; exit 1; }
echo "$ARMS ${A_FROM:-A}" > "$O/arms.key"
{ printf 'tree %s (wheel sha256 %s)\nisolate args %s\narms %s (A_FROM=%s); images:\n' "$TREE" "$WANT_SHA" "$ISOLATE_ARGS" "$ARMS" "${A_FROM:-A}"
  for a in $(echo "$ARMS" | grep -o .); do printf '  %s  %s  flags %s  %s\n' "$a" "$(arm_img "$a")" "$(arm_flags "$a")" "$(sha256sum "$(arm_img "$a")/libarcadedb.so" | cut -d' ' -f1)"; done
  printf 'workloads warm, ingest; python %s, numpy %s\ncpus %s; %s; %s; rounds %s cap %s; deadline %s; started %s\n' "$PYV" "$NP" "$CPUS" "$(uname -r)" "$(grep -m1 'model name' /proc/cpuinfo)" "$N" "$MAX" "$(date -d @"$NIGHT_DEADLINE" '+%F %T')" "$(date '+%F %T')"
  cat "$H/SHA256SUMS"; cat "$IMG/IMAGES.sha256" 2> /dev/null; } > "$O/arms.txt"
thr() { echo $(( $(cat /sys/devices/system/cpu/cpu$T0/thermal_throttle/core_throttle_total_time_ms) + $(cat /sys/devices/system/cpu/cpu$T1/thermal_throttle/core_throttle_total_time_ms) )); }
temp() { night_temp_c || echo 0; }
arms_of() { echo "$ARMS"; }
perm() { local a=$1 k=$2 s r; s=$(( (k / 2) % ${#a} )); r="${a:s}${a:0:s}"; [ $((k % 2)) = 1 ] && r=$(printf '%s' "$r" | rev); echo "$r"; }
timed_done() { local wl=$1 k=$2 a n=0 t=0; for a in $(arms_of | grep -o .); do t=$((t + 1)); [ -s "$D/$wl.$a.$k.txt" ] && [ -s "$D/$wl.$a.$k.meta" ] && n=$((n + 1)); done; [ "$n" = "$t" ]; }
drop_unit() { local wl=$1 k=$2 a; for a in $(arms_of | grep -o .); do rm -f "${D:?}/$wl.$a.$k.txt" "${D:?}/$wl.$a.$k.meta"; done; }
sweep() { local f p wl k; for f in "$D"/*.txt "$D"/*.meta; do [ -e "$f" ] || continue; p=$(basename "${f%.*}"); wl=${p%%.*}; k=${p##*.}
  timed_done "$wl" "$k" || { echo "$(date +%T) unit $wl round $k incomplete from an earlier start: deleted"; drop_unit "$wl" "$k"; }; done; }
last_round() { local f k m=-1 p; for f in "$D"/*.meta; do [ -e "$f" ] || continue; p=$(basename "${f%.meta}"); k=${p##*.}; [ "$k" -gt "$m" ] && m=$k; done; echo "$m"; }
analyse() { # score.py: ab.py figures, ab-score.md, ab.txt, weak.txt; under the lock when it is free (the queue may be timing), at low priority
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
unit() { # wl k
  local wl=$1 k=$2 a
  timed_done "$wl" "$k" && return 0
  night_take || { echo "$(date +%T) deadline: $wl round $k not started"; analyse; exit 75; }
  for a in $(perm "$(arms_of)" "$k" | grep -o .); do
    timed "$wl" "$a" "$k" || { night_release; drop_unit "$wl" "$k"; echo "$(date +%T) $wl round $k dropped (deadline + 30 min)"; analyse; exit 75; }
  done
  night_release
  if [ "$k" = 0 ]; then for a in $(arms_of | grep -o .); do grep -a -q "^CHECK ok $wl" "$D/$wl.$a.0.txt" || { echo "$(date +%T) round 0 failed its checks ($wl $a)"; exit 2; }; done; fi; }
round() { unit warm "$1"; unit ingest "$1"; }
sweep
for k in $(seq 0 "$N"); do round "$k"; done
while :; do
  analyse; [ $SCORE_RC = 0 ] && break
  [ $SCORE_RC = 3 ] || { echo "score.py failed (rc $SCORE_RC): see $O/score.out"; exit 1; }
  a=$(last_round); [ "$a" -ge "$MAX" ] && break
  for k in $((a + 1)) $((a + 2)); do [ "$k" -le "$MAX" ] && round "$k"; done
done
echo "rounds 0..$(last_round); weak list ($O/weak.txt):"; cat "$O/weak.txt"; grep -E "^==|clean pairs|VERDICT|median" "$O/ab.txt"; echo ALLDONE
