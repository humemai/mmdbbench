#!/usr/bin/env bash
# REMOVE WHEN: the vector-paths-20261028 study (README.md here) is reported or dropped.
# run_ab.sh (TIMED, laptop cores 6,7): per-path cost of a top-10 vector query over ONE LSM_VECTOR index (100k SIFT128, EUCLIDEAN, upstream main e353330c5c, re-pinned 2026-10-29), shapes java-api / java-api-default / sql-plain / cypher-search / cypher-querynodes (unfiltered unit
# `none`) and java-allow / sql-filter / cypher-search-where at 50 / 10 / 1 / 0.1 % kept (units t500 t100 t10 t1). Needs prep.sh to have run (prebuilt $PREP, classes in $CLS); never builds anything itself.
# Protocol = ../vecparam-107-ab-laptop-20261028/run_ab.sh (night_lib gates): ONE UNIT-ROUND = every shape of the unit once, one fresh JVM each, under ONE hold of the shared timed lock (night_take/night_release); night_arm_gate before every run;
# the shapes of a unit run in a rotated order (rotated by (round / 2) places, reversed on odd rounds: every shape meets every position equally often), the pairs of README.md are formed afterwards from the runs of the same unit and round (score.py);
# A/A (README 2026-11-06 amendment): every unit-round also runs the unit's reference shape a second time as java-api-z (unit none) / java-allow-z (units tN): 6 resp. 4 shapes per round, so the rotation period is 12 resp. 8 rounds (8 does not divide the 12 rounds: the A/A measures any order bias on the same footing); run_one.sh strips the -z.
# round 0 is dropped by ab.py (warm-up); tools/ab.py --noise; rounds 0..NROUNDS (12), then +2 until every gating figure has >= 10 clean pairs, at most round MAXR (24).
# No unit-round starts after $NIGHT_DEADLINE; one that cannot finish by DEADLINE + 30 min is deleted whole and the script exits 75; at every start an incomplete unit-round is deleted.
# Exit 0 = ALLDONE (ab-score.md says whether it is weak at the cap), 75 = paused, 1 = refused (a pinned file/jar/database/class changed, 3 runs in a row without CHECK ok, score.py crashed).
# Env: OUT (default ab, relative to this folder), NROUNDS, MAXR, CPUS (default 6,7; dry runs elsewhere), NIGHT_DRY=1, NIGHT_LOCK (dry runs), UNITS_ONLY="none t1" (a subset), NQ, WARM, WARMS, EF, JVMFLAGS (env.sh).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1; . "$H/../laptop-night-queue-20261022/night_lib.sh"
export NIGHT_DEADLINE=${NIGHT_DEADLINE:-$(( $(date +%s) + 43200 ))}
N=${NROUNDS:-12}; MAX=${MAXR:-24}; [ "$MAX" -lt "$N" ] && MAX=$N
CPUS=${CPUS:-6,7}; T0=${CPUS%,*}; T1=${CPUS#*,}; export CPUS; export CS_FROM_RUN_AB=1
O=${OUT:-ab}; case $O in /*) ;; *) O=$H/$O;; esac; D=$O/ab; mkdir -p "$D"
# ---- pins: the code, the engine, the classes, the database must be the ones that were prepared ----
( cd "$H" && nice -n 19 sha256sum -c --quiet SHA256SUMS ) || { echo "pinned file changed: stop"; exit 1; }
grep -q "$FULL_SHA" "$JARS/../BUILD-INFO.txt" 2> /dev/null || { echo "jars $JARS are not upstream main $FULL_SHA (BUILD-INFO.txt): stop"; exit 1; }
[ -s "$PREP/prep.txt" ] && [ -s "$PREP/db.pins" ] && [ -s "$PREP/classes.sha256" ] || { echo "$PREP is not prepared (prep.sh): stop"; exit 1; }
( cd "$CLS" && nice -n 19 sha256sum -c --quiet "$PREP/classes.sha256" ) || { echo "compiled classes changed: stop"; exit 1; }
nice -n 19 sha256sum -c --quiet "$PREP/data.sha256" || { echo "data files changed: stop"; exit 1; }
[ "$( cd "$PREP/db" && find . -type f ! -name '*.lck' -printf '%P %s\n' | LC_ALL=C sort )" = "$(cat "$PREP/db.pins")" ] || { echo "database files differ from db.pins: stop"; exit 1; }
ID="$FULL_SHA $(cat "$PREP/prep.txt" | tr '\n' ' ') $(sha256sum < "$PREP/db.pins") $(sha256sum < "$PREP/classes.sha256") ef $EF nq $NQ warm $WARM/$WARMS $JVMFLAGS"
if [ -s "$O/pins.txt" ] && [ "$(cat "$O/pins.txt")" != "$ID" ]; then echo "$O was started on other pins: stop (use another OUT)"; exit 1; fi
echo "$ID" > "$O/pins.txt"
printf 'engine upstream main %s (jars %s); image %s; units %s; shapes per unit: none = %s ; tN = %s\nEF %s NQ %s WARM %s WARMS %s JVMFLAGS %s\ncpus %s; %s; %s; rounds %s cap %s; deadline %s; started %s\n' \
  "$FULL_SHA" "$JARS" "$IMG" "${UNITS_ONLY:-$UNITS}" "$(shapes_all_of none)" "$(shapes_all_of t1)" "$EF" "$NQ" "$WARM" "$WARMS" "$JVMFLAGS" "$CPUS" "$(uname -r)" "$(grep -m1 'model name' /proc/cpuinfo)" "$N" "$MAX" "$(date -d @"$NIGHT_DEADLINE" '+%F %T')" "$(date '+%F %T')" > "$O/arms.txt"
cat "$H/SHA256SUMS" >> "$O/arms.txt"; cat "$PREP/prep.txt" >> "$O/arms.txt"
thr() { echo $(( $(cat /sys/devices/system/cpu/cpu$T0/thermal_throttle/core_throttle_total_time_ms) + $(cat /sys/devices/system/cpu/cpu$T1/thermal_throttle/core_throttle_total_time_ms) )); }
temp() { night_temp_c || echo 0; }
KINDS="${UNITS_ONLY:-$UNITS}"
perm() { local k=$1; shift; local a=("$@") n=$# s i r=() rr=(); s=$(( (k / 2) % n )); for ((i = 0; i < n; i++)); do r+=("${a[$(( (i + s) % n ))]}"); done
  if [ $((k % 2)) = 1 ]; then for ((i = n - 1; i >= 0; i--)); do rr+=("${r[$i]}"); done; r=("${rr[@]}"); fi; echo "${r[@]}"; }
timed_done() { local u=$1 k=$2 s n=0 t=0; for s in $(shapes_all_of "$u"); do t=$((t + 1)); [ -s "$D/$u.$s.$k.txt" ] && [ -s "$D/$u.$s.$k.meta" ] && n=$((n + 1)); done; [ "$n" = "$t" ]; }
drop_unit() { local u=$1 k=$2 s; for s in $(shapes_all_of "$u"); do rm -f "${D:?}/$u.$s.$k.txt" "${D:?}/$u.$s.$k.meta"; done; }
sweep() { local f p u k; for f in "$D"/*.txt "$D"/*.meta; do [ -e "$f" ] || continue; p=$(basename "${f%.*}"); u=${p%%.*}; k=${p##*.}
  timed_done "$u" "$k" || { echo "$(date +%T) unit $u round $k incomplete from an earlier start: deleted"; drop_unit "$u" "$k"; }; done; }
last_round() { local f k m=-1 p; for f in "$D"/*.meta; do [ -e "$f" ] || continue; p=$(basename "${f%.meta}"); k=${p##*.}; [ "$k" -gt "$m" ] && m=$k; done; echo "$m"; }
analyse() { if night_take; then nice -n 19 uv run --no-project python -I "$H/score.py" "$O" > "$O/score.out" 2>&1; SCORE_RC=$?; night_release; else nice -n 19 uv run --no-project python -I "$H/score.py" "$O" > "$O/score.out" 2>&1; SCORE_RC=$?; fi; }
FAILS=0; SCORE_RC=0
timed() { # unit shape k: 0 done, 1 night_arm_gate gave up (drop the unit-round); exits 1 after three runs in a row without CHECK ok
  local u=$1 s=$2 k=$3 f=$D/$1.$2.$3 t0 p0 m0
  [ -s "$f.txt" ] && [ -s "$f.meta" ] && { night_arm_ref_from_meta "$f.meta"; return 0; }
  night_arm_gate || return 1
  p0=$(temp); m0=$(thr); t0=$(date +%s.%N)
  NAME=nightq-vpaths-$u-$s-$k "$H/run_one.sh" "$u" "$s" > "$f.txt" 2>&1
  echo "{\"t0\": $t0, \"t1\": $(date +%s.%N), \"pkg_c\": $p0, \"throttle_ms\": $(( $(thr) - m0 ))}" > "$f.meta"
  if grep -a -q "^CHECK ok $u.$s\$" "$f.txt"; then FAILS=0; else FAILS=$((FAILS + 1)); echo "$(date +%T) $u.$s round $k: no CHECK ok ($FAILS in a row; see $f.txt)"; fi
  echo "$(date +%T) $u.$s round $k done"
  [ "$FAILS" -ge 3 ] && { echo "3 runs in a row without CHECK ok: stop; outputs in $D"; night_release; exit 1; }
  return 0; }
unit() { # unit k
  local u=$1 k=$2 s
  timed_done "$u" "$k" && return 0
  night_take || { echo "$(date +%T) deadline: $u round $k not started"; analyse; exit 75; }
  for s in $(perm "$k" $(shapes_all_of "$u")); do
    timed "$u" "$s" "$k" || { night_release; drop_unit "$u" "$k"; echo "$(date +%T) $u round $k dropped (deadline + 30 min)"; analyse; exit 75; }
  done
  night_release
  if [ "$k" = 0 ]; then for s in $(shapes_all_of "$u"); do grep -a -q "^CHECK ok $u.$s\$" "$D/$u.$s.0.txt" || { echo "$(date +%T) round 0 failed its checks ($u.$s)"; exit 2; }; done; fi; }
round() { local u; for u in $KINDS; do unit "$u" "$1"; done; }
sweep
for k in $(seq 0 "$N"); do round "$k"; done
while :; do
  analyse; [ $SCORE_RC = 0 ] && break
  [ $SCORE_RC = 3 ] || { echo "score.py failed (rc $SCORE_RC): see $O/score.out"; exit 1; }
  a=$(last_round); [ "$a" -ge "$MAX" ] && break
  for k in $((a + 1)) $((a + 2)); do [ "$k" -le "$MAX" ] && round "$k"; done
done
echo "rounds 0..$(last_round); weak list ($O/weak.txt):"; cat "$O/weak.txt"; grep -E "^==|clean pairs|VERDICT|median" "$O/ab.txt" | head -150; echo ALLDONE
