#!/usr/bin/env bash
# REMOVE WHEN: the bucket-freespace study (../bucket-freespace-ab-20261022/README.md) is finished and its figures are in the report. 2026-10-23.
# Laptop night-queue driver for ../bucket-freespace-ab-20261022 (thin: its env.sh, prep.sh, run_one.sh, probe.py, to_jsonl.py, pin/ run unchanged). A = merge base 564fcc964f, B = PR head 733686c048 of #10577, one wheel, two trees differing in the engine jar.
# Protocol of ../savepoint-ab-laptop-20261023/run_ab.sh: ABBA, round 0 dropped by ab.py, cores 6,7, 12 rounds then +2 to 10 clean pairs per figure, cap MAXR (24); every ROUND holds the timed lock (night_take/night_release), night_gate before every process,
# tools/ab.py --noise. Empty-run guard: a run without a RESULT line is removed (a resume retries it); EMPTY_MAX (3) in a row end the script with exit 4. Exit 0 = ALLDONE, 75 = paused at the deadline, 1 = refused (pin sha256, prep, warm-up), 2 = round 0 failed its checks, 4 = empty runs.
# Env: OUT (default ./ab), MAXR, NROUNDS (dry runs), CPUS (default 6,7), NIGHT_DRY=1, NIGHT_LOCK (dry runs), SCALE/PASSES (probe; dry runs only), TREE (prep.sh output; default the study folder's tree/).
set -u
H=$(cd "$(dirname "$0")" && pwd); S=$(cd "$H/../bucket-freespace-ab-20261022" && pwd); H=$S; . "$S/env.sh"; H=$(cd "$(dirname "$0")" && pwd); . "$H/../laptop-night-queue-20261022/night_lib.sh"
N=${NROUNDS:-12}; MAX=${MAXR:-24}; [ "$MAX" -lt "$N" ] && MAX=$N; O=${OUT:-$H/ab}; case $O in /*) ;; *) O=$H/$O;; esac; mkdir -p "$O"; TOOLS=$H/../../tools; CPUS=${CPUS:-6,7}; T0=${CPUS%,*}; T1=${CPUS#*,}
NOISE=${NOISE:-$HOME/build-scratch/laptop_noise.jsonl}; EMPTY=0; EMPTY_MAX=${EMPTY_MAX:-3}
if [ -n "${NIGHT_DEADLINE:-}" ]; then echo "$NIGHT_DEADLINE" > "$O/deadline"; else [ -s "$O/deadline" ] || date -d "tomorrow 01:30" +%s > "$O/deadline"; fi
export NIGHT_DEADLINE=$(cat "$O/deadline")
( cd "$PIN" && nice -n 19 sha256sum -c --quiet SHA256SUMS ) || { echo "pinned files changed (sha256): stop"; exit 1; }
nice -n 19 "$S/prep.sh" "$PIN" "$TREE" || { echo "prep.sh failed"; exit 1; }
{ echo "A = merge base 564fcc964f (every bucket insert walks every slot); B = PR head 733686c048 (page summary); same wheel, trees $TREE-A / $TREE-B, python $PYV, JPype1 $JP, heap ${BF_HEAP:-4g}"; cat "$PIN/PIN.txt"
  echo "laptop cpus $CPUS; rounds $N cap $MAX; SCALE=${SCALE:-1} PASSES=${PASSES:-3}; $(uname -r); $(grep -m1 'model name' /proc/cpuinfo); deadline $(date -d @"$NIGHT_DEADLINE" '+%F %T')"; } > "$O/arms.txt"
if [ ! -s "$O/warmup.txt" ] || ! grep -q 'warm ok' "$O/warmup.txt"; then   # uv cache warm-up WITH the network (untimed); every timed process then runs UV_OFFLINE=1
  nice -n 19 taskset -c "${WARM_CPUS:-4,5,8-15}" bash -c '. "$1/env.sh"; run_arm A -c "import jpype, arcadedb_embedded; from arcadedb_embedded.jvm import start_jvm; start_jvm(heap_size=\"512m\"); print(\"warm ok\")"' _ "$S" > "$O/warmup.txt" 2>&1
  grep -q 'warm ok' "$O/warmup.txt" || { echo "uv warm-up failed: see $O/warmup.txt"; exit 1; }
fi
export UV_OFFLINE=1
thr() { echo $(( $(cat /sys/devices/system/cpu/cpu$T0/thermal_throttle/core_throttle_total_time_ms) + $(cat /sys/devices/system/cpu/cpu$T1/thermal_throttle/core_throttle_total_time_ms) )); }
temp() { echo $(( $(cat /sys/class/thermal/thermal_zone7/temp) / 1000 )); }
analyse() { python3 "$S/to_jsonl.py" "$O"; : > "$O/ab.txt"
  for j in "$O"/fig-*.jsonl; do [ -e "$j" ] || continue; f=$(basename "$j" .jsonl)
    { echo "== $f"; python3 "$TOOLS/ab.py" "$j" --noise "$NOISE" 2>&1; } >> "$O/ab.txt"; done; }
min_clean() { awk '/^==/{n++} /^clean pairs/{gsub(",","",$3); if (m=="" || $3+0<m) m=$3+0} END{print (n? (m==""?0:m) : 0)}' "$O/ab.txt"; }
one() { local arm=$1 k=$2 f=$O/$1.$2; [ -s "$f.txt" ] && [ -s "$f.meta" ] && return 0
  night_gate || return 1
  local t0 p0 m0; t0=$(date +%s.%N); p0=$(temp); m0=$(thr)
  CPUS=$CPUS "$S/run_one.sh" "$arm" > "$f.txt"
  echo "{\"t0\": $t0, \"t1\": $(date +%s.%N), \"pkg_c\": $p0, \"throttle_ms\": $(( $(thr) - m0 ))}" > "$f.meta"
  if grep -aq '^RESULT' "$f.txt"; then EMPTY=0; echo "$(date +%T) $arm round $k done ($(grep -a -c '^CHECK ok' "$f.txt") CHECK ok)"
  else EMPTY=$((EMPTY + 1)); echo "$(date +%T) $arm round $k: NO RESULT LINE ($EMPTY in a row, abort at $EMPTY_MAX); output:" >&2; tail -n 8 "$f.txt" >&2; mv -f "$f.txt" "$f.noresult.$EMPTY"; rm -f "$f.meta"
    [ "$EMPTY" -ge "$EMPTY_MAX" ] && { echo "$(date -Is) bucket-freespace ABORT: $EMPTY runs in a row produced no RESULT line (see $O/*.noresult.*); nothing below this was timed" >&2; exit 4; }; fi; return 0; }
pair() { local k=$1; [ -s "$O/A.$k.txt" ] && [ -s "$O/A.$k.meta" ] && [ -s "$O/B.$k.txt" ] && [ -s "$O/B.$k.meta" ] && return 0
  night_take || { echo "$(date +%T) deadline: round $k not started"; exit 75; }
  if [ $((k % 2)) = 0 ]; then one A $k && one B $k; else one B $k && one A $k; fi || { night_release; rm -f "$O"/[AB].$k.txt "$O"/[AB].$k.meta; echo "$(date +%T) round $k dropped (deadline + 30 min)"; analyse; exit 75; }
  night_release
  if [ "$k" = 0 ] && ! { [ "$(grep -a -c '^CHECK ok' "$O/A.0.txt")" -ge "${NCHECK:-3}" ] && [ "$(grep -a -c '^CHECK ok' "$O/B.0.txt")" -ge "${NCHECK:-3}" ]; }; then
    echo "$(date +%T) round 0 failed its checks (see $O/A.0.txt, $O/B.0.txt)"; exit 2; fi; }
for k in $(seq 0 "$N"); do pair $k; done
analyse; k=$N
while [ "$k" -lt "$MAX" ]; do mc=$(min_clean); [ "${mc:-0}" -ge 10 ] && break; pair $((k + 1)); [ "$((k + 2))" -le "$MAX" ] && pair $((k + 2)); k=$((k + 2)); analyse; done
analyse; grep -E "^==|clean pairs|VERDICT|median|COLLISION" "$O/ab.txt"; echo ALLDONE
