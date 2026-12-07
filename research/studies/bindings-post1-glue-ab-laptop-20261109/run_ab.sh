#!/usr/bin/env bash
# REMOVE WHEN: the bindings-post1-glue-ab-laptop study (README.md here) is finished and its verdict is folded into the post1 release record.
# run_ab.sh (timed): the released 26.11.1 wheel (A) against the post1 candidate wheel (B) of each backend, plus A again (Z, the A/A control) in the four GATING units. One UNIT round = one fresh process per arm (glue_ab.py), under ONE hold of the shared timed lock
# (night_lib.sh night_take/night_release). night_arm_gate (DECISIONS #214) runs before every timed arm: night_gate, then the arms after the first wait until the package is within 2 C of the first arm's start temperature (at most NIGHT_COOL_CAP_S, default 120 s).
# Arm order inside a unit: the arm string ("ABZ" or "AB") rotated by (k/2) positions and REVERSED on odd rounds (ABBA over two rounds); round 0 is dropped by ab.py (warm-up). Ratios are B/A and Z/A (time, below 1 = B faster).
# REFUSES TO START (exit 4) without the candidate: the variables GLUE_B_NATIVE_WHL, GLUE_B_NATIVE_SHA256, GLUE_B_JVM_WHL, GLUE_B_JVM_SHA256 (environment or candidate.env) must be set, the files must exist and match their sha256; the message names every problem.
# Plan (README section 4): rounds 0..NROUNDS (default 12) for GATING, CONTROL and CONFOUNDED units, then +2 rounds at a time only while score.py says a gating or control figure is WEAK, at most round MAXR (default 14); INFO units run rounds 0..INFO_ROUNDS (default 6) and are never topped up.
# Deadline: no unit starts after $NIGHT_DEADLINE (the queue's; by hand without one: now + 12 h); a unit that cannot finish by DEADLINE + 30 min is deleted whole and the script exits 75. At every start a unit with only some of its runs finished is deleted too. Finished runs are skipped, so the study resumes over several nights.
# Exit 0 = ALLDONE (read ab-score.md: it says whether anything is weak or invalid at the cap), 75 = paused, 1 = refused (a tree or the OUT directory's wheels changed), 3 consecutive runs without CHECK ok, or score.py crashed; 4 = candidate not ready.
# Env: OUT (default ab, relative to this folder), NROUNDS, MAXR (a given NROUNDS also caps the top-up unless MAXR is given), INFO_ROUNDS, CPUS (default 6,7; untimed smoke 14,15), NIGHT_DRY=1 (no gates), NIGHT_LOCK (smoke: a throwaway), GLUE_SCALE (full | smoke),
#      GLUE_UNITS (space separated unit names, smoke only), GLUE_SMOKE_NOCAND=1 (untimed smoke only, needs NIGHT_DRY=1 and CPUS other than 6,7: the B arm runs the released tree, no candidate needed).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1; . "$H/../laptop-night-queue-20261022/night_lib.sh"
export NIGHT_DEADLINE=${NIGHT_DEADLINE:-$(( $(date +%s) + 43200 ))}
N=${NROUNDS:-12}; MAX=${MAXR:-${NROUNDS:-14}}; [ "$MAX" -lt "$N" ] && MAX=$N
IR=${INFO_ROUNDS:-6}; [ "$IR" -gt "$N" ] && IR=$N
CPUS=${CPUS:-6,7}; T0=${CPUS%,*}; T1=${CPUS#*,}; export CPUS; export CS_FROM_RUN_AB=1   # run_one.sh refuses cores 6,7 without it
export GLUE_SCALE=${GLUE_SCALE:-full}
O=${OUT:-ab}; case $O in /*) ;; *) O=$H/$O;; esac; D=$O/ab; mkdir -p "$D" "$WORK"
SMOKE=
if [ -n "${GLUE_SMOKE_NOCAND:-}" ]; then
  { [ -n "${NIGHT_DRY:-}" ] && [ "$CPUS" != 6,7 ]; } || { echo "run_ab.sh: GLUE_SMOKE_NOCAND is for untimed dry runs only (NIGHT_DRY=1 and CPUS other than 6,7): refusing" >&2; exit 4; }
  SMOKE=1; export GLUE_B_IS_A=1
  nice -n 19 bash "$H/prep.sh" A || exit 1
  CAND_NOTE="SMOKE: the B arm runs the released tree (no candidate)"
else
  glue_load_candidate
  if ! prob=$(glue_candidate_check); then printf 'run_ab.sh: REFUSING TO START, the candidate is not ready:\n%s\n' "$prob" >&2; exit 4; fi
  nice -n 19 bash "$H/prep.sh" all || exit $?
  CAND_NOTE="B native $GLUE_B_NATIVE_WHL sha256 $GLUE_B_NATIVE_SHA256; B jvm $GLUE_B_JVM_WHL sha256 $GLUE_B_JVM_SHA256"
fi
for nm in A-native A-jvm ${SMOKE:+} $( [ -n "$SMOKE" ] || echo B-native B-jvm ); do
  [ "$(cat "$BASE/x/$nm.treesha")" = "$(glue_tree_sha "$BASE/x/$nm")" ] || { echo "run_ab.sh: tree $nm changed since prep.sh: stop" >&2; exit 1; }
done
ID="A native $SHA_A_native A jvm $SHA_A_jvm ${CAND_NOTE}"
if [ -s "$O/wheel.txt" ] && [ "$(cat "$O/wheel.txt")" != "$ID" ]; then echo "$O was started on another pair ('$(cat "$O/wheel.txt")'), now '$ID': stop (use another OUT)" >&2; exit 1; fi
echo "$ID" > "$O/wheel.txt"
{
  echo "A (and Z) = released 26.11.1: native sha256 $SHA_A_native tree $(cat "$BASE/x/A-native.treesha"); jvm sha256 $SHA_A_jvm tree $(cat "$BASE/x/A-jvm.treesha")"
  echo "B = $CAND_NOTE"
  [ -n "$SMOKE" ] || echo "B trees: native $(cat "$BASE/x/B-native.treesha"), jvm $(cat "$BASE/x/B-jvm.treesha")"
  echo "heap: JVM $HEAP_NOTE_J; native $HEAP_NOTE_N"
  echo "python $PYV, numpy $NP, pyarrow $PA, pandas $PD, JPype1 $JP (JVM arms only)"
  echo "scale $GLUE_SCALE; cpus $CPUS; $(uname -r); $(grep -m1 'model name' /proc/cpuinfo)"
  echo "rounds 0..$N (cap $MAX), info rounds 0..$IR; deadline $(date -d @"$NIGHT_DEADLINE" '+%F %T'); started $(date '+%F %T')"
  echo "units: gating $UNITS_GATING | control $UNITS_CONTROL | confounded $UNITS_CONFOUNDED | info $UNITS_INFO"
  echo "cgroup of this script: $(tr '\n' ' ' < /proc/self/cgroup)"
  for f in README.md glue_ab.py run_ab.sh run_one.sh score.py env.sh prep.sh; do echo "file: $f $(sha256sum "$H/$f" | cut -d' ' -f1)"; done
} > "$O/arms.txt"
thr() { echo $(( $(cat /sys/devices/system/cpu/cpu$T0/thermal_throttle/core_throttle_total_time_ms) + $(cat /sys/devices/system/cpu/cpu$T1/thermal_throttle/core_throttle_total_time_ms) )); }
temp() { night_temp_c || echo 0; }   # by thermal-zone TYPE (night_lib.sh)
want() { [ -z "${GLUE_UNITS:-}" ] || case " $GLUE_UNITS " in *" $1 "*) return 0;; *) return 1;; esac; }
arms_of() { local e; for e in $UNITS_GATING $UNITS_CONTROL $UNITS_CONFOUNDED $UNITS_INFO; do [ "${e%%:*}" = "$1" ] && { echo "${e#*:}"; return; }; done; echo AB; }
perm() { local a=$1 k=$2 s r; s=$(( (k / 2) % ${#a} )); r="${a:s}${a:0:s}"; [ $((k % 2)) = 1 ] && r=$(printf '%s' "$r" | rev); echo "$r"; }
timed_done() { local u=$1 k=$2 a n=0 t=0; for a in $(arms_of "$u" | grep -o .); do t=$((t + 1)); [ -s "$D/$u.$a.$k.txt" ] && [ -s "$D/$u.$a.$k.meta" ] && n=$((n + 1)); done; [ "$n" = "$t" ]; }
drop_unit() { local u=$1 k=$2 a; for a in $(arms_of "$u" | grep -o .); do mv -f "${D:?}/$u.$a.$k.txt" "${D:?}/$u.$a.$k.dropped" 2> /dev/null; rm -f "${D:?}/$u.$a.$k.meta"; done; }
sweep() { local f p u k; for f in "$D"/*.txt "$D"/*.meta; do [ -e "$f" ] || continue; p=$(basename "${f%.*}"); u=${p%%.*}; k=${p##*.}
  timed_done "$u" "$k" || { echo "$(date +%T) unit $u round $k incomplete from an earlier start: dropped"; drop_unit "$u" "$k"; }; done; }
last_round() { local f k m=-1 p; for f in "$D"/*.meta; do [ -e "$f" ] || continue; p=$(basename "${f%.meta}"); k=${p##*.}; case ${p%%.*} in j_li_impar|n_read|j_read) continue;; esac; [ "$k" -gt "$m" ] && m=$k; done; echo "$m"; }
analyse() { # score.py: ab.py figures, ab-score.md, ab.txt, weak.txt; under the lock when it is free (the queue may be timing), at low priority
  if night_take; then nice -n 19 uv run --no-project python -I "$H/score.py" "$O" > "$O/score.out" 2>&1; SCORE_RC=$?; night_release; else nice -n 19 uv run --no-project python -I "$H/score.py" "$O" > "$O/score.out" 2>&1; SCORE_RC=$?; fi; }
FAILS=0; SCORE_RC=0
timed() { # unit arm k: 0 done, 1 night_arm_gate gave up (drop the unit); exits 1 after three runs in a row without CHECK ok
  local u=$1 arm=$2 k=$3 f=$D/$1.$2.$3 t0 p0 m0
  [ -s "$f.txt" ] && [ -s "$f.meta" ] && return 0
  night_arm_gate || return 1
  p0=$(temp); m0=$(thr); t0=$(date +%s.%N)
  "$H/run_one.sh" "$u" "$arm" > "$f.txt" 2> "$f.err"
  echo "{\"t0\": $t0, \"t1\": $(date +%s.%N), \"pkg_c\": $p0, \"throttle_ms\": $(( $(thr) - m0 )), \"ncores\": 2}" > "$f.meta"
  if grep -a -q "^CHECK ok $u\$" "$f.txt"; then FAILS=0; else FAILS=$((FAILS + 1)); echo "$(date +%T) $u $arm round $k: no CHECK ok ($FAILS in a row; see $f.txt and $f.err)"; fi
  echo "$(date +%T) $u $arm round $k done"
  [ "$FAILS" -ge 3 ] && { echo "3 runs in a row without CHECK ok: stop; outputs in $D"; night_release; exit 1; }
  return 0; }
unit() { # unit k
  local u=$1 k=$2 a
  timed_done "$u" "$k" && return 0
  night_take || { echo "$(date +%T) deadline: $u round $k not started"; analyse; exit 75; }
  for a in $(perm "$(arms_of "$u")" "$k" | grep -o .); do
    timed "$u" "$a" "$k" || { night_release; drop_unit "$u" "$k"; echo "$(date +%T) $u round $k dropped (deadline + 30 min)"; analyse; exit 75; }
  done
  night_release
  if [ "$k" = 0 ]; then for a in $(arms_of "$u" | grep -o .); do grep -a -q "^CHECK ok $u\$" "$D/$u.$a.0.txt" || echo "$(date +%T) WARNING round 0: $u arm $a has no CHECK ok (see $D/$u.$a.0.txt and .err)"; done; fi; }
round_main() { local e; for e in $UNITS_GATING $UNITS_CONTROL $UNITS_CONFOUNDED; do want "${e%%:*}" && unit "${e%%:*}" "$1"; done; }
round_info() { local e; for e in $UNITS_INFO; do want "${e%%:*}" && unit "${e%%:*}" "$1"; done; }
sweep
for k in $(seq 0 "$N"); do round_main "$k"; [ "$k" -le "$IR" ] && round_info "$k"; done
while :; do
  analyse; [ $SCORE_RC = 0 ] && break
  [ $SCORE_RC = 3 ] || { echo "score.py failed (rc $SCORE_RC): see $O/score.out"; exit 1; }
  a=$(last_round); [ "$a" -ge "$MAX" ] && break
  for k in $((a + 1)) $((a + 2)); do [ "$k" -le "$MAX" ] && round_main "$k"; done
done
echo "rounds 0..$(last_round); weak or invalid list ($O/weak.txt):"; cat "$O/weak.txt"; tail -n 3 "$O/ab-score.md"; echo ALLDONE
