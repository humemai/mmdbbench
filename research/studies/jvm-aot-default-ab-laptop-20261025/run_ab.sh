#!/usr/bin/env bash
# REMOVE WHEN: the jvm-aot-default-ab-laptop study (README.md in this folder) is finished and its verdict is folded into DECISIONS (JVM wheel AOT default).
# run_ab.sh (timed): should the JVM wheel turn the JDK 25 AOT cache on by default? Arms on the main CI wheel (env.sh): A = ARCADEDB_AOT unset (the shipped default), B = ARCADEDB_AOT=1 with the cache trained by the bindings' own flow
# (mkcache: one training start, one promoting start, one verifying start, ONCE per OUT directory before round 0), Z = A again (the A/A control). One ARM of one round = COLD_N cold processes (first-script figures, median) + STEADY_N steady process(es),
# all under ONE hold of the shared timed lock per round (night_lib.sh night_take/night_release); night_arm_gate (DECISIONS #214) before every timed ARM: night_gate, then the arms after the first wait until the package is within 2 C of the first
# arm's start temperature (cap NIGHT_COOL_CAP_S, 120 s). Arm order: ABZ rotated by (k/2) places and REVERSED on odd rounds (every pair in both orders in each block of two rounds); round 0 is dropped by ab.py (warm-up).
# Stop rule (score.py): rounds 0..NROUNDS (default 12), then +2 rounds until every gated figure has >= 10 clean pairs and is resolved (README), at most round MAXR (default 30; a given NROUNDS caps the top-up unless MAXR is given: dry runs).
# Deadline: no round starts after $NIGHT_DEADLINE (the queue's; by hand without one: now + 12 h); a round that cannot finish by DEADLINE + 30 min (night_arm_gate gave up) is deleted whole and the script exits 75 (resumed later);
# at every start a round with an arm missing is deleted too. Finished rounds are skipped. The cache is made ONCE: later starts only verify it and refuse (exit 1) to rebuild it once any round exists.
# Exit 0 = ALLDONE (ab-score.md says whether it is weak at the cap), 75 = paused, 1 = refused (pinned file or tree changed, cache unusable after rounds exist, 3 runs in a row without CHECK ok), 2 = round 0 failed its checks.
# Env: OUT (default ab, relative to this folder), NROUNDS, MAXR, COLD_N, STEADY_N, CPUS (default 6,7; dry runs 14,15), NIGHT_DRY=1 (no gates, no cool-down), NIGHT_LOCK (dry runs: a throwaway), JAD_BASE (dry runs: own base dir),
# DOCS_N / LK / CY / CYW / NV / NE / CNV / CNE (dry runs: smaller shapes).
set -u
H=$(cd "$(dirname "$0")" && pwd); export OUT=${OUT:-ab}; . "$H/env.sh" || exit 1; . "$H/../laptop-night-queue-20261022/night_lib.sh"
export NIGHT_DEADLINE=${NIGHT_DEADLINE:-$(( $(date +%s) + 43200 ))}
N=${NROUNDS:-12}; MAX=${MAXR:-${NROUNDS:-30}}; [ "$MAX" -lt "$N" ] && MAX=$N
CPUS=${CPUS:-6,7}; T0=${CPUS%,*}; T1=${CPUS#*,}; export CPUS; export CS_FROM_RUN_AB=1   # run_one.sh refuses cores 6,7 without it
O=$OUT; case $O in /*) ;; *) O=$H/$O;; esac; D=$O/ab; mkdir -p "$D" "$WORK"
if [ -s "$O/wheel.txt" ] && [ "$(cat "$O/wheel.txt")" != "$WANT_SHA" ]; then echo "$O was started on '$(cat "$O/wheel.txt")', now '$WANT_SHA': stop (use another OUT)"; exit 1; fi
( cd "$H" && nice -n 19 sha256sum -c --quiet SHA256SUMS ) || { echo "pinned file changed: stop"; exit 1; }
nice -n 19 bash "$H/prep.sh" || exit 1
echo "$WANT_SHA" > "$O/wheel.txt"
now() { date +%s.%N; }
wall() { python3 -c "print(round($2-$1,1))"; }
mkcache() { # the cache the way a user gets it, in a throwaway-free directory of this OUT: (1) the reference wall of the training program without AOT, (2) the first AOT start trains (the process exits normally; the JVM writes the file at exit),
  # (3) the next AOT start promotes the file (the bindings check it with the bundled JVM) and uses it, (4) one more start verifies it as arm B will see it. creation.txt = the informational one-time costs.
  local c=$CACHE_DIR s e ok tmpn
  rm -rf "$c"; mkdir -p "$c"; : > "$c/creation.txt"
  s=$(now); "$H/run_one.sh" A train > "$c/train-noaot.log" 2>&1; e=$(now); echo "train_noaot_wall_s $(wall "$s" "$e")" >> "$c/creation.txt"
  s=$(now); TRAIN_AOT=1 EXPECT_AOT=any "$H/run_one.sh" B train > "$c/train-aot.log" 2>&1; e=$(now); echo "train_aot_wall_s $(wall "$s" "$e")" >> "$c/creation.txt"
  grep -a -q "^CHECK ok train" "$c/train-aot.log" || { echo "training run failed (see $c/train-aot.log)"; return 1; }
  tmpn=$(ls "$c" | grep -c '\.tmp'); echo "training_tmp_files_after_exit $tmpn" >> "$c/creation.txt"
  s=$(now); TRAIN_AOT=1 EXPECT_AOT=1 "$H/run_one.sh" B cold > "$c/promote.txt" 2>&1; e=$(now); echo "promote_run_wall_s $(wall "$s" "$e") (cold_jvm_ms $(sed -n 's/^RESULT cold_jvm_ms \([^ ]*\).*/\1/p' "$c/promote.txt"), cold_total_ms $(sed -n 's/^RESULT cold_total_ms \([^ ]*\).*/\1/p' "$c/promote.txt"))" >> "$c/creation.txt"
  verify || return 1
  echo "cache_bytes $(stat -c %s "$CACHE") sha256 $(sha256sum "$CACHE" | cut -d' ' -f1)" >> "$c/creation.txt"; ls -l "$c" >> "$c/creation.txt"; date '+%F %T' > "$c/READY"; }
verify() { # arm B's cold start must find the final cache, map it and say so (CHECK ok cold with EXPECT_AOT=1); the file must be the one recorded
  "$H/run_one.sh" B cold 2>&1 | grep -a -q "^CHECK ok cold" || return 1
  [ ! -s "$CACHE_DIR/creation.txt" ] || ! grep -q '^cache_bytes' "$CACHE_DIR/creation.txt" || [ "$(sha256sum "$CACHE" | cut -d' ' -f1)" = "$(sed -n 's/^cache_bytes [0-9]* sha256 \([0-9a-f]*\).*/\1/p' "$CACHE_DIR/creation.txt")" ]; }
night_take || { echo "$(date +%T) deadline before the cache step"; exit 75; }
if [ -s "$CACHE_DIR/READY" ]; then
  verify || { if ls "$D"/B.*.txt > /dev/null 2>&1; then echo "cache unusable after rounds exist: stop"; night_release; exit 1; fi; rm -f "$CACHE_DIR/READY"; }
fi
if [ ! -s "$CACHE_DIR/READY" ]; then mkcache || { echo "cache creation or verification failed: stop (see $CACHE_DIR)"; night_release; exit 1; }; fi
night_release
printf 'wheel %s\nsha256 %s, tree %s\nheap %s; python %s, numpy %s, JPype1 %s\narms: A ARCADEDB_AOT unset; B ARCADEDB_AOT=1 ARCADEDB_AOT_CACHE=%s; Z = A again (A/A). cold processes per arm per round %s, steady %s\ncpus %s; %s; %s; rounds %s cap %s; deadline %s; started %s\n--- cache creation (one-time, informational)\n' \
  "$WHEEL_FILE" "$WANT_SHA" "$WANT_TREE" "$HEAP_ARGS" "$PYV" "$NP" "$JP" "$CACHE" "$COLD_N" "$STEADY_N" "$CPUS" "$(uname -r)" "$(grep -m1 'model name' /proc/cpuinfo)" "$N" "$MAX" "$(date -d @"$NIGHT_DEADLINE" '+%F %T')" "$(date '+%F %T')" > "$O/arms.txt"
cat "$CACHE_DIR/creation.txt" >> "$O/arms.txt"; cat "$H/SHA256SUMS" >> "$O/arms.txt"
thr() { echo $(( $(cat /sys/devices/system/cpu/cpu$T0/thermal_throttle/core_throttle_total_time_ms) + $(cat /sys/devices/system/cpu/cpu$T1/thermal_throttle/core_throttle_total_time_ms) )); }
temp() { night_temp_c || echo 0; }
ARMS=ABZ
perm() { local a=$1 k=$2 s r; s=$(( (k / 2) % ${#a} )); r="${a:s}${a:0:s}"; [ $((k % 2)) = 1 ] && r=$(printf '%s' "$r" | rev); echo "$r"; }
arm_done() { [ -s "$D/$1.$2.txt" ] && [ -s "$D/$1.$2.meta" ]; }
round_done() { local a; for a in $(echo "$ARMS" | grep -o .); do arm_done "$a" "$1" || return 1; done; }
drop_round() { local a; for a in $(echo "$ARMS" | grep -o .); do rm -f "${D:?}/$a.$1.txt" "${D:?}/$a.$1.meta"; done; }
sweep() { local f p k; for f in "$D"/*.txt "$D"/*.meta; do [ -e "$f" ] || continue; p=$(basename "${f%.*}"); k=${p##*.}; round_done "$k" || { echo "$(date +%T) round $k incomplete from an earlier start: deleted"; drop_round "$k"; }; done; }
last_round() { local f k m=-1 p; for f in "$D"/*.meta; do [ -e "$f" ] || continue; p=$(basename "${f%.meta}"); k=${p##*.}; [ "$k" -gt "$m" ] && m=$k; done; echo "$m"; }
analyse() { if night_take; then nice -n 19 python3 -I "$H/score.py" "$O" > "$O/score.out" 2>&1; SCORE_RC=$?; night_release; else nice -n 19 python3 -I "$H/score.py" "$O" > "$O/score.out" 2>&1; SCORE_RC=$?; fi; }
FAILS=0; SCORE_RC=0
timed() { # arm k: 0 done, 1 night_arm_gate gave up (drop the round); exits 1 after three arm-runs in a row without all their CHECK ok lines
  local arm=$1 k=$2 f=$D/$1.$2 t0 p0 m0 i nc ns
  arm_done "$arm" "$k" && return 0
  night_arm_gate || return 1
  p0=$(temp); m0=$(thr); t0=$(now); : > "$f.txt"
  for i in $(seq 1 "$COLD_N"); do "$H/run_one.sh" "$arm" cold >> "$f.txt" 2>&1; done
  for i in $(seq 1 "$STEADY_N"); do "$H/run_one.sh" "$arm" steady >> "$f.txt" 2>&1; done
  echo "{\"t0\": $t0, \"t1\": $(now), \"pkg_c\": $p0, \"throttle_ms\": $(( $(thr) - m0 ))}" > "$f.meta"
  nc=$(grep -a -c '^CHECK ok cold' "$f.txt"); ns=$(grep -a -c '^CHECK ok steady' "$f.txt")
  if [ "$nc" = "$COLD_N" ] && [ "$ns" = "$STEADY_N" ]; then FAILS=0; else FAILS=$((FAILS + 1)); echo "$(date +%T) arm $arm round $k: CHECK ok cold $nc/$COLD_N, steady $ns/$STEADY_N ($FAILS in a row; see $f.txt)"; fi
  echo "$(date +%T) arm $arm round $k done"
  [ "$FAILS" -ge 3 ] && { echo "3 arm-runs in a row without all their CHECK ok: stop; outputs in $D"; night_release; exit 1; }
  return 0; }
round() { # k
  local k=$1 a
  round_done "$k" && return 0
  night_take || { echo "$(date +%T) deadline: round $k not started"; analyse; exit 75; }
  for a in $(perm "$ARMS" "$k" | grep -o .); do
    timed "$a" "$k" || { night_release; drop_round "$k"; echo "$(date +%T) round $k dropped (deadline + 30 min)"; analyse; exit 75; }
  done
  night_release
  if [ "$k" = 0 ]; then for a in $(echo "$ARMS" | grep -o .); do [ "$(grep -a -c '^CHECK ok' "$D/$a.0.txt")" = $((COLD_N + STEADY_N)) ] || { echo "$(date +%T) round 0 failed its checks (arm $a)"; exit 2; }; done; fi; }
sweep
for k in $(seq 0 "$N"); do round "$k"; done
while :; do
  analyse; [ $SCORE_RC = 0 ] && break
  [ $SCORE_RC = 3 ] || { echo "score.py failed (rc $SCORE_RC): see $O/score.out"; exit 1; }
  a=$(last_round); [ "$a" -ge "$MAX" ] && break
  for k in $((a + 1)) $((a + 2)); do [ "$k" -le "$MAX" ] && round "$k"; done
done
echo "rounds 0..$(last_round); weak list ($O/weak.txt):"; cat "$O/weak.txt"; grep -E "^==|clean pairs|VERDICT|median" "$O/ab.txt"; echo ALLDONE
