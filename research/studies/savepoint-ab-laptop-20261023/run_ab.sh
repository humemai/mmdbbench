#!/usr/bin/env bash
# REMOVE WHEN: the savepoint-ab-laptop study (README in this folder) is finished and its figures are in the report.
# run_ab.sh: statement savepoints ON (A) against OFF (B) on ONE engine jar (the #10572 merge commit 93a5781ed5), through the bindings, on the laptop. Protocol of ../savepoint-ab-20261022 (mini version, README there) with the
# night-queue changes of ../native-ab-laptop-20261022/run_ab.sh: ABBA (even rounds A,B; odd B,A), round 0 dropped by ab.py, cores 6,7, nice 0, 12 rounds then +2 until every figure has >= 10 clean pairs, at most MAXR (default 24);
# every ROUND holds the shared timed lock (night_lib.sh night_take/night_release), night_gate before every process, tools/ab.py --noise ~/build-scratch/laptop_noise.jsonl.
# Deadline: $OUT/deadline (epoch seconds; created at the first start from $NIGHT_DEADLINE, else tomorrow 01:30 KST): no round starts after it; a round that cannot finish by DEADLINE + 30 min is deleted whole and the script exits 75.
# Exit 0 = ALLDONE (ab.txt final), 75 = paused at the deadline (start it again: finished runs are skipped), 1 = refused (pinned file changed, prep failed, uv warm-up failed), 2 = round 0 failed its checks.
# Env: OUT (default ./ab), MAXR, NROUNDS (default 12; dry runs), CPUS (default 6,7; dry runs 14,15), NIGHT_DRY=1 (no gates, no timing claims), NIGHT_LOCK (dry runs: a throwaway), SCALE/PASSES (probe; dry runs only).
# 2026-10-25 (DECISIONS #214): night_arm_gate (night_lib.sh) runs before every timed arm HERE (run_one.sh then runs with GATE=0): the second arm of a lock hold waits until the package is within 2 C of the first arm's start temperature
# (at most NIGHT_COOL_CAP_S, default 120 s, then it goes on and ab.py's 5 C start-temperature rule decides); pkg_c is read right after the gate.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"; . "$H/../laptop-night-queue-20261022/night_lib.sh"
N=${NROUNDS:-12}; MAX=${MAXR:-24}; [ "$MAX" -lt "$N" ] && MAX=$N; O=${OUT:-$H/ab}; case $O in /*) ;; *) O=$H/$O;; esac; mkdir -p "$O"; TOOLS=$H/../../tools; CPUS=${CPUS:-6,7}; T0=${CPUS%,*}; T1=${CPUS#*,}
NOISE=${NOISE:-$HOME/build-scratch/laptop_noise.jsonl}
# 2026-10-23 (DECISIONS #209): a NIGHT_DEADLINE in the environment (the queue's rolling deadline) wins and is stored; the stored file or tomorrow 01:30 apply only to a by-hand start without one.
if [ -n "${NIGHT_DEADLINE:-}" ]; then echo "$NIGHT_DEADLINE" > "$O/deadline"; else [ -s "$O/deadline" ] || date -d 'tomorrow 01:30' +%s > "$O/deadline"; fi
export NIGHT_DEADLINE=$(cat "$O/deadline")
( cd "$PIN" && nice -n 19 sha256sum -c --quiet SHA256SUMS ) || { echo "pinned files changed (sha256): stop"; exit 1; }
nice -n 19 "$H/prep.sh" "$PIN" "$TREE" || { echo "prep.sh failed"; exit 1; }
printf 'A savepoints ON (engine default, arcadedb.txStatementSavepointMaxEntries=100000); B savepoints OFF (-Darcadedb.txStatementSavepointMaxEntries=0 through start_jvm(jvm_args=[...])); same tree %s, python %s, JPype1 %s, heap %s\ncpus %s; rounds %s cap %s; SCALE=%s PASSES=%s; %s; %s; deadline %s\n' \
  "$TREE" "$PYV" "$JP" "${SP_HEAP:-4g}" "$CPUS" "$N" "$MAX" "${SCALE:-1}" "${PASSES:-3}" "$(uname -r)" "$(grep -m1 'model name' /proc/cpuinfo)" "$(date -d @"$NIGHT_DEADLINE" '+%F %T')" > "$O/arms.txt"; cat "$PIN/PIN.txt" >> "$O/arms.txt"
if [ ! -s "$O/warmup.txt" ] || ! grep -q 'warm ok' "$O/warmup.txt"; then   # uv cache warm-up WITH the network (untimed, low priority); every timed process then runs UV_OFFLINE=1
  nice -n 19 taskset -c "${WARM_CPUS:-4,5,8-15}" bash -c '. "$1/env.sh"; run_arm A -c "import jpype, arcadedb_embedded; from arcadedb_embedded.jvm import start_jvm; start_jvm(heap_size=\"512m\"); print(\"warm ok\")"' _ "$H" > "$O/warmup.txt" 2>&1
  grep -q 'warm ok' "$O/warmup.txt" || { echo "uv warm-up failed: see $O/warmup.txt"; exit 1; }
fi
export UV_OFFLINE=1
thr() { echo $(( $(cat /sys/devices/system/cpu/cpu$T0/thermal_throttle/core_throttle_total_time_ms) + $(cat /sys/devices/system/cpu/cpu$T1/thermal_throttle/core_throttle_total_time_ms) )); }
temp() { night_temp_c || echo 0; }   # by thermal-zone TYPE (night_lib.sh)
analyse() { python3 "$H/to_jsonl.py" "$O"; : > "$O/ab.txt"
  for j in "$O"/fig-*.jsonl; do [ -e "$j" ] || continue; f=$(basename "$j" .jsonl)
    { echo "== $f"; python3 "$TOOLS/ab.py" "$j" --noise "$NOISE" 2>&1; } >> "$O/ab.txt"; done; }
min_clean() { awk '/^==/{n++} /^clean pairs/{gsub(",","",$3); if (m=="" || $3+0<m) m=$3+0} END{print (n? (m==""?0:m) : 0)}' "$O/ab.txt"; }
one() { local arm=$1 k=$2 f=$O/$1.$2; [ -s "$f.txt" ] && [ -s "$f.meta" ] && { night_arm_ref_from_meta "$f.meta"; return 0; }
  local t0 p0 m0 rc; [ "${GATE:-1}" = 1 ] && { night_arm_gate || return 1; }
  t0=$(date +%s.%N); p0=$(temp); m0=$(thr)
  CPUS=$CPUS GATE=0 "$H/run_one.sh" "$arm" > "$f.txt"; rc=$?; [ $rc = 3 ] && return 1
  echo "{\"t0\": $t0, \"t1\": $(date +%s.%N), \"pkg_c\": $p0, \"throttle_ms\": $(( $(thr) - m0 ))}" > "$f.meta"; echo "$(date +%T) $arm round $k done ($(grep -a -c '^CHECK ok' "$f.txt") CHECK ok)"; }
pair() { local k=$1; night_take || { echo "$(date +%T) deadline: round $k not started"; exit 75; }
  if [ $((k % 2)) = 0 ]; then one A $k && one B $k; else one B $k && one A $k; fi || { night_release; rm -f "$O"/[AB].$k.txt "$O"/[AB].$k.meta; echo "$(date +%T) round $k dropped (deadline + 30 min)"; analyse; exit 75; }
  night_release
  if [ "$k" = 0 ] && ! { [ "$(grep -a -c '^CHECK ok' "$O/A.0.txt")" -ge "${NCHECK:-2}" ] && [ "$(grep -a -c '^CHECK ok' "$O/B.0.txt")" -ge "${NCHECK:-2}" ]; }; then
    echo "$(date +%T) round 0 failed its checks (see $O/A.0.txt, $O/B.0.txt)"; exit 2; fi; }
for k in $(seq 0 "$N"); do pair $k; done
analyse; k=$N
while [ "$k" -lt "$MAX" ]; do mc=$(min_clean); [ "${mc:-0}" -ge 10 ] && break; pair $((k + 1)); [ "$((k + 2))" -le "$MAX" ] && pair $((k + 2)); k=$((k + 2)); analyse; done
analyse; grep -E "^==|clean pairs|VERDICT|median|COLLISION" "$O/ab.txt"; echo ALLDONE
