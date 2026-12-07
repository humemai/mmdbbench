#!/usr/bin/env bash
# REMOVE WHEN: the native-inline-ab-laptop study (README in this folder) is finished and its ratios are posted on the dev2 release issue.
# run_ab.sh: A = published native preview wheel 26.10.2.dev1, B = the native-inline build (jvector scalar force-inline) of the same version; ratio B/A < 1 = native-inline is faster (env.sh, README.md).
# One ROUND = two workloads, each an A run and a B run (4 timed processes): vec (vc7.py, 100k x 128-d row inserts, LSM_VECTOR build, 1000 searches) and sql (probe.py sql: 1M rows, warm query figures).
# ABBA: even rounds A,B; odd rounds B,A, per workload. Round 0 is dropped by ab.py. Each round holds the shared timed lock (night_lib.sh night_take/night_release); night_gate runs before every timed process.
# Stop rule (score.py): rounds 0..NROUNDS (default 12), then +2 rounds until every gating figure has >= 10 clean pairs and a 95% CI width <= 0.10 (ratio scale), at most round MAXR (default 30).
# Deadline: no round starts after $NIGHT_DEADLINE; a round that cannot finish by DEADLINE + 30 min (night_gate gave up) is deleted whole and the script exits 75; at every start an incomplete round
# (fewer than 4 finished runs, e.g. after a SIGTERM) is deleted too. Finished rounds are skipped, so the study resumes over several nights.
# Exit 0 = ALLDONE (ab-score.md says whether it is weak at the cap), 75 = paused, 1 = refused (a pinned file or tree changed), the workloads fail (3 runs in a row without a valid result) or score.py crashed.
# Env: OUT (default ab, relative to this folder), NROUNDS, MAXR (a given NROUNDS also caps the top-up unless MAXR is given: dry runs), CPUS (default 6,7; dry runs use 14,15), NICE (default 0).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"; . "$H/../laptop-night-queue-20261022/night_lib.sh"
N=${NROUNDS:-12}; MAX=${MAXR:-${NROUNDS:-30}}; [ "$MAX" -lt "$N" ] && MAX=$N
CPUS=${CPUS:-6,7}; T0=${CPUS%,*}; T1=${CPUS#*,}; NICE=${NICE:-0}
O=${OUT:-ab}; case $O in /*) ;; *) O=$H/$O;; esac; mkdir -p "$O/ab" "$WORK/A" "$WORK/B" "$WORK/probe"
( cd "$H" && nice -n 19 sha256sum -c --quiet SHA256SUMS ) || { echo "pinned file changed: stop"; exit 1; }
nice -n 19 bash "$H/prep.sh" || exit 1
printf 'A published wheel (dev1) %s\nB native-inline wheel (CI run 39807672763) %s\npython %s, numpy %s, isolate args %s\ncpus %s, nice %s; %s; %s; started %s\n' "$WHEEL_A" "$WHEEL_B" "$PYV" "$NP" "$ISOLATE_ARGS" "$CPUS" "$NICE" "$(uname -r)" "$(grep -m1 'model name' /proc/cpuinfo)" "$(date '+%F %T')" > "$O/arms.txt"; cat "$H/SHA256SUMS" >> "$O/arms.txt"
echo "tree A $TREE_SHA_A, tree B $TREE_SHA_B" >> "$O/arms.txt"
thr() { echo $(( $(cat /sys/devices/system/cpu/cpu$T0/thermal_throttle/core_throttle_total_time_ms) + $(cat /sys/devices/system/cpu/cpu$T1/thermal_throttle/core_throttle_total_time_ms) )); }
temp() { echo $(( $(cat /sys/class/thermal/thermal_zone7/temp) / 1000 )); }
FAILS=0; SCORE_RC=0; D=$O/ab
round_complete() { local wl arm; for wl in vec sql; do for arm in A B; do [ -s "$D/$wl.$arm.$1.meta" ] || return 1; done; done; }
drop_round() { local wl arm; for wl in vec sql; do for arm in A B; do rm -f "${D:?}/${wl:?}.${arm:?}.${1:?}.log" "${D:?}/${wl:?}.${arm:?}.${1:?}.meta"; done; done; }
last_round() { local f k m=-1; for f in "$D"/*.meta; do [ -e "$f" ] || continue; k=${f%.meta}; k=${k##*.}; [ "$k" -gt "$m" ] && m=$k; done; echo $m; }
sweep() { local f k; for f in "$D"/*.log "$D"/*.meta; do [ -e "$f" ] || continue; k=${f%.*}; k=${k##*.}
  round_complete "$k" || { echo "$(date +%T) round $k incomplete from an earlier start: deleted"; drop_round "$k"; }; done; }
analyse() { # ab.py figures, ab-score.md, ab.txt, weak.txt; under the lock when it is free (the nightly may be timing), at low priority
  if night_take; then nice -n 19 python3 -I "$H/score.py" "$O" > "$O/score.out" 2>&1; SCORE_RC=$?; night_release; else nice -n 19 python3 -I "$H/score.py" "$O" > "$O/score.out" 2>&1; SCORE_RC=$?; fi; }
one() { # arm k wl: 0 done, 1 night_gate gave up (drop the round), 2 three runs in a row without a valid result (stop)
  local arm=$1 k=$2 wl=$3 f=$D/$3.$1.$2 t0 p0 m0
  night_gate || return 1
  mkdir -p "$WORK/$arm"; t0=$(date +%s.%N); p0=$(temp); m0=$(thr)
  # one fresh process per run; the arm is only the PYTHONPATH tree; every other variable is equal
  local run=(env -u ARCADEDB_NATIVE_LIB ARCADEDB_BACKEND=native ARCADEDB_NATIVE_ISOLATE_ARGS="$ISOLATE_ARGS" PYTHONPATH="$ALIAS:$TREE/$arm" VC_LOAD=row
             taskset -c "$CPUS" nice -n "$NICE" uv run --no-project --offline --python "$PYV" --with "numpy==$NP" python)
  case $wl in
    vec) "${run[@]}" "$VEC" "$WORK/$arm" > "$f.log" 2>&1 ;;
    sql) "${run[@]}" "$PROBE" sql > "$f.log" 2>&1 ;;
  esac
  echo "{\"t0\": $t0, \"t1\": $(date +%s.%N), \"pkg_c\": $p0, \"throttle_ms\": $(( $(thr) - m0 ))}" > "$f.meta"
  if { [ "$wl" = vec ] && grep -qaE 'LOAD_S=.*ROWS=1000' "$f.log"; } || { [ "$wl" = sql ] && grep -qa 'CHECK ok sql' "$f.log"; }; then FAILS=0
  else FAILS=$((FAILS + 1)); echo "$(date +%T) $wl $arm round $k: no valid result (see $f.log)"; [ "$FAILS" -ge 3 ] && return 2; fi
  echo "$(date +%T) $wl $arm round $k done"; }
round() { # k
  local k=$1 wl rc=0
  round_complete "$k" && return 0
  night_take || { echo "$(date +%T) deadline: round $k not started"; analyse; exit 75; }
  for wl in vec sql; do
    if [ $((k % 2)) = 0 ]; then one A "$k" "$wl" && one B "$k" "$wl"; else one B "$k" "$wl" && one A "$k" "$wl"; fi
    rc=$?; [ $rc != 0 ] && break
  done
  night_release
  case $rc in
    0) ;;
    1) drop_round "$k"; echo "$(date +%T) round $k dropped (deadline + 30 min)"; analyse; exit 75;;
    *) echo "$(date +%T) the workloads fail (3 runs in a row without a valid result): stop; logs in $D"; exit 1;;
  esac; }
sweep
for k in $(seq 0 "$N"); do round "$k"; done
while :; do
  analyse; [ $SCORE_RC = 0 ] && break
  [ $SCORE_RC = 3 ] || { echo "score.py failed (rc $SCORE_RC): see $O/score.out"; exit 1; }
  a=$(last_round); [ "$a" -ge "$MAX" ] && break
  for k in $((a + 1)) $((a + 2)); do [ "$k" -le "$MAX" ] && round "$k"; done
done
echo "rounds 0..$(last_round); weak list ($O/weak.txt):"; cat "$O/weak.txt"; grep -E "^==|clean pairs|VERDICT|median" "$O/ab.txt"; echo ALLDONE
