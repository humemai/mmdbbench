#!/usr/bin/env bash
# REMOVE WHEN: the native-compat-ab-laptop study (native-preview-20261022/README.md, "ab.py score") is finished and its ratios are posted on #10581/#10624.
# run_ab.sh: -march=compatibility (B, the shipped image) against the x86-64-v3 image (A, reference); ratio B/A > 1 = compatibility is slower. Rerun, as a night-queue study, of native-preview-20261022/ab_native.sh
# (its 2026-10-23 pass ran beside the night queue without the timed lock and is set aside in native-preview-20261022/ab-shared-cores-20261023/). Same workloads (vc7.py row mode 100k x 128-d; nv.py oltp; nv.py sql 1M rows;
# 12 figures), same A/A control (compatibility against compatibility), same files (hashes in SHA256SUMS), cores 6,7, tools/ab.py --noise, ABBA (even rounds A,B; odd rounds B,A, per workload), round 0 dropped by ab.py.
# One ROUND = vec, oltp, sql, each as an A run and a B run (6 timed processes, about 5.6 min); each round holds the shared timed lock (night_lib.sh night_take/night_release); night_gate runs before every timed process.
# Phases: AB rounds 0..NROUNDS (default 16), AA rounds 0..NAA (default 12); then ./score.py (the stop rule): not weak (every A/B figure >= 10 clean pairs and CI width <= 0.10, every A/A "no detectable difference") = done;
# weak = +2 rounds in the weak set (AB up to round MAXR, default 40; AA up to MAXAA, default 24), score again. The study may span several nights: it resumes from the rounds on disk.
# Deadline: no round starts after $NIGHT_DEADLINE; a round that cannot finish by DEADLINE + 30 min (night_gate gave up) is deleted whole and the script exits 75. At every start an incomplete round (fewer than 6 finished
# runs, e.g. after a SIGTERM) is deleted too, so every pair of a round is one uninterrupted stretch; finished rounds are skipped.
# Exit 0 = ALLDONE (ab-score.md says whether it is weak at the caps), 75 = paused, 1 = refused (a pinned file or the binding source changed) or the workloads fail (3 runs in a row without a result) or score.py crashed.
# Env: OUT (default ab2, relative to this folder), NROUNDS, NAA, MAXR, MAXAA (a given NROUNDS/NAA also caps the top-up unless MAXR/MAXAA is given: dry runs), CPUS (default 6,7; dry runs use 14,15), NICE (default 0).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"; . "$H/../laptop-night-queue-20261022/night_lib.sh"
N=${NROUNDS:-16}; NA=${NAA:-12}; MAX=${MAXR:-${NROUNDS:-40}}; MAXAA=${MAXAA:-${NAA:-24}}; [ "$MAX" -lt "$N" ] && MAX=$N; [ "$MAXAA" -lt "$NA" ] && MAXAA=$NA
CPUS=${CPUS:-6,7}; T0=${CPUS%,*}; T1=${CPUS#*,}; NICE=${NICE:-0}
O=${OUT:-ab2}; case $O in /*) ;; *) O=$H/$O;; esac; mkdir -p "$O/ab" "$O/aa" "$WORK"
( cd "$H" && nice -n 19 sha256sum -c --quiet SHA256SUMS ) || { echo "pinned file changed: stop"; exit 1; }
[ "$(git -C "$WT" rev-parse HEAD:bindings/python/src 2>/dev/null)" = "$WT_SRC_TREE" ] && [ -z "$(git -C "$WT" status --porcelain -- bindings/python/src)" ] || { echo "binding source in $WT changed: stop"; exit 1; }
printf 'A x86-64-v3 image %s\nB compatibility image %s\nA/A: B image against B image\npython %s, numpy %s; binding src tree %s; ARCADEDB_NATIVE_SKIP_CPU_CHECK=1\ncpus %s, nice %s; %s; %s; started %s\n' \
  "$LIB_V3" "$LIB_COMPAT" "$("$PY" -c 'import sys; print(sys.version.split()[0])')" "$("$PY" -c 'import numpy; print(numpy.__version__)')" "$WT_SRC_TREE" "$CPUS" "$NICE" "$(uname -r)" "$(grep -m1 'model name' /proc/cpuinfo)" "$(date '+%F %T')" > "$O/arms.txt"; cat "$H/SHA256SUMS" >> "$O/arms.txt"
thr() { echo $(( $(cat /sys/devices/system/cpu/cpu$T0/thermal_throttle/core_throttle_total_time_ms) + $(cat /sys/devices/system/cpu/cpu$T1/thermal_throttle/core_throttle_total_time_ms) )); }
temp() { echo $(( $(cat /sys/class/thermal/thermal_zone7/temp) / 1000 )); }
FAILS=0; SCORE_RC=0
round_complete() { local wl arm; for wl in vec oltp sql; do for arm in A B; do [ -s "$O/$1/$wl.$arm.$2.meta" ] || return 1; done; done; }
drop_round() { local wl arm; for wl in vec oltp sql; do for arm in A B; do rm -f "$O/$1/$wl.$arm.$2.log" "$O/$1/$wl.$arm.$2.meta"; done; done; }
last_round() { local f k m=-1; for f in "$O/$1"/*.meta; do [ -e "$f" ] || continue; k=${f%.meta}; k=${k##*.}; [ "$k" -gt "$m" ] && m=$k; done; echo $m; }
sweep() { local st f k; for st in ab aa; do for f in "$O/$st"/*.log "$O/$st"/*.meta; do [ -e "$f" ] || continue; k=${f%.*}; k=${k##*.}
  round_complete "$st" "$k" || { echo "$(date +%T) $st round $k incomplete from an earlier start: deleted"; drop_round "$st" "$k"; }; done; done; }
analyse() { # ab.py figures, ab-score.md, ab.txt, weak.txt; under the lock when it is free (the nightly may be timing), at low priority
  if night_take; then nice -n 19 python3 -I "$H/score.py" "$O" > "$O/score.out" 2>&1; SCORE_RC=$?; night_release; else nice -n 19 python3 -I "$H/score.py" "$O" > "$O/score.out" 2>&1; SCORE_RC=$?; fi; }
one() { # st arm lib k wl: 0 done, 1 night_gate gave up (drop the round), 2 three runs in a row without a result (stop)
  local st=$1 arm=$2 lib=$3 k=$4 wl=$5 f=$O/$1/$5.$2.$4 W=$WORK/$1-$2 t0 p0 m0
  night_gate || return 1
  mkdir -p "$W"; t0=$(date +%s.%N); p0=$(temp); m0=$(thr)
  case $wl in
    vec) ARCADEDB_NATIVE_LIB=$lib taskset -c "$CPUS" nice -n "$NICE" "$PY" "$SPIKE/vc7.py" "$W" > "$f.log" 2>&1 ;;
    *)   ARCADEDB_NATIVE_LIB=$lib taskset -c "$CPUS" nice -n "$NICE" "$PY" "$SPIKE/nonvec/nv.py" "$wl" "$W" > "$f.log" 2>&1 ;;
  esac
  echo "{\"t0\": $t0, \"t1\": $(date +%s.%N), \"pkg_c\": $p0, \"throttle_ms\": $(( $(thr) - m0 ))}" > "$f.meta"
  if grep -qaE 'LOAD_S=|NVRESULT' "$f.log"; then FAILS=0; else FAILS=$((FAILS + 1)); echo "$(date +%T) $st $wl $arm round $k: no result line (see $f.log)"; [ "$FAILS" -ge 3 ] && return 2; fi
  echo "$(date +%T) $st $wl $arm round $k done"; }
round() { # st libA libB k
  local st=$1 la=$2 lb=$3 k=$4 wl rc=0
  round_complete "$st" "$k" && return 0
  night_take || { echo "$(date +%T) deadline: $st round $k not started"; analyse; exit 75; }
  for wl in vec oltp sql; do
    if [ $((k % 2)) = 0 ]; then one "$st" A "$la" "$k" "$wl" && one "$st" B "$lb" "$k" "$wl"; else one "$st" B "$lb" "$k" "$wl" && one "$st" A "$la" "$k" "$wl"; fi
    rc=$?; [ $rc != 0 ] && break
  done
  night_release
  case $rc in
    0) ;;
    1) drop_round "$st" "$k"; echo "$(date +%T) $st round $k dropped (deadline + 30 min)"; analyse; exit 75;;
    *) echo "$(date +%T) the workloads fail (3 runs in a row without a result): stop; logs in $O/$st"; exit 1;;
  esac; }
sweep
for k in $(seq 0 "$N"); do round ab "$LIB_V3" "$LIB_COMPAT" "$k"; done
for k in $(seq 0 "$NA"); do round aa "$LIB_COMPAT" "$LIB_COMPAT" "$k"; done
while :; do
  analyse; [ $SCORE_RC = 0 ] && break
  [ $SCORE_RC = 3 ] || { echo "score.py failed (rc $SCORE_RC): see $O/score.out"; exit 1; }
  grow=0
  if grep -qv '^A/A' "$O/weak.txt" && [ "$(last_round ab)" -lt "$MAX" ]; then a=$(last_round ab); for k in $((a + 1)) $((a + 2)); do [ "$k" -le "$MAX" ] && round ab "$LIB_V3" "$LIB_COMPAT" "$k"; done; grow=1; fi
  if grep -q '^A/A' "$O/weak.txt" && [ "$(last_round aa)" -lt "$MAXAA" ]; then a=$(last_round aa); for k in $((a + 1)) $((a + 2)); do [ "$k" -le "$MAXAA" ] && round aa "$LIB_COMPAT" "$LIB_COMPAT" "$k"; done; grow=1; fi
  [ $grow = 0 ] && break
done
echo "rounds: ab 0..$(last_round ab), aa 0..$(last_round aa); weak list ($O/weak.txt):"; cat "$O/weak.txt"; grep -E "^==|clean pairs|VERDICT|median" "$O/ab.txt"; echo ALLDONE
