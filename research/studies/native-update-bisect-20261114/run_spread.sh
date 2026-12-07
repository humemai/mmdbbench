#!/usr/bin/env bash
# REMOVE WHEN: the native-update-bisect study (README.md here) is finished and its verdict is folded into ArcadeData/arcadedb-python#404.
# run_spread.sh (timed; README amendment 6, written before any run of it): the arm-set VARIANT "spread" of run_ab.sh, unit n_crudcell only, eight arms: A and Z = 26.11.1 published (Z is the A/A control), P = 26.11.1.post3 published, B = the CI build of the post3 commit of run 43520464492 (R0),
# E F G H = four more CI builds of the same commit (R1 to R4); env-spread.sh pins every wheel. One UNIT round = one fresh process per arm (bisect_ab.py through run_one_spread.sh) under ONE hold of the timed lock (night_take / night_release); night_arm_gate (DECISIONS #214) runs before every timed arm.
# ROUND ORDER: the registered one, spread_perm of env-spread.sh (README amendment 6): an odd round runs A first and then the seven other arms in a shifted zigzag order, an even round (round 0 included) runs them in reverse and A last, so rounds (2j-1, 2j) are a palindrome and A bookends each pair; round 0 is dropped by ab.py (warm-up).
# Ratios are X/A (time per operation, below 1 = X faster). REFUSES TO START (exit 4) while a wheel is missing; exit 1 when a wheel or a tree differs from its pin, when a script of SHA256SUMS changed since it was written, or when an unpacked tree changed since prep_spread.sh.
# Plan (README amendment 6): rounds 0..NROUNDS (default 14: round 0 is the warm-up, rounds 1 to 14 are one full period of the order, 14 pairs per figure); then +2 rounds (one more palindrome pair) at a time ONLY while score.py says a gating figure is WEAK, at most round MAXR (default 20). No round is added because a result looks close. INVALID is never topped up (rc 5 of score.py).
# Deadline: no unit round starts after $NIGHT_DEADLINE (by hand without one: now + 12 h); a unit round that cannot finish by DEADLINE + 30 min is deleted whole and the script exits 75. At every start a unit round with only some of its runs finished is deleted too. Finished runs are skipped, so the study resumes.
# Exit 0 = ALLDONE (read ab-score.md: it says whether anything is weak or invalid at the cap), 75 = paused, 1 = refused or 3 consecutive runs without CHECK ok or score.py crashed; 4 = wheels not ready.
# Env: OUT (default ab3, relative to this folder), NROUNDS, MAXR, CPUS (default 6,7; untimed dry runs elsewhere), NIGHT_DRY=1 (no gates), NIGHT_LOCK (dry run: a throwaway), NUB_SCALE (full | smoke), STUDY_UNITS (dry runs only), SCORE_NOISE=none (dry run), NUB_SPREAD_FAKE (dry runs only, dry_spread.sh).
set -u
H=$(cd "$(dirname "$0")" && pwd); export NUB_ENV_VARIANT=env-spread.sh; . "$H/env.sh" || exit 1
CPUS=${CPUS:-6,7}
# README amendment 7: the mini's dry run uses the SAME threads as the timed run (4,6: the dry run must prove the real pair), so the guard below cannot tell a dry run from a timed one by the threads.
# NIGHT_DRY=1 (no gates, a throwaway lock) marks a dry run, and mini_run.sh refuses to start when NIGHT_DRY is set, so a timed run never carries it.
if { [ "$CPUS" = 6,7 ] || [ "$CPUS" = 4,6 ]; } && [ -z "${NIGHT_DRY:-}" ]; then
  [ -z "${NUB_UNITS:-}" ] || { echo "run_spread.sh: NUB_UNITS is for untimed dry runs only: refusing on the timed threads" >&2; exit 4; }
  [ -z "${STUDY_UNITS:-}" ] || { echo "run_spread.sh: STUDY_UNITS is for untimed dry runs only: refusing on the timed threads" >&2; exit 4; }
  [ "${NUB_SCALE:-full}" = full ] || { echo "run_spread.sh: NUB_SCALE=${NUB_SCALE} is for untimed dry runs only: refusing on the timed threads" >&2; exit 4; }
  [ -z "${NUB_SPREAD_FAKE:-}" ] || { echo "run_spread.sh: NUB_SPREAD_FAKE (fake wheels) is for dry runs only: refusing on the timed threads" >&2; exit 4; }
fi
( cd "$H" && sha256sum -c --quiet SHA256SUMS ) || { echo "run_spread.sh: a script changed since SHA256SUMS was written (a rule or harness change after registration is a new study or a dated README amendment with a new SHA256SUMS): stop" >&2; exit 1; }
. "$H/../laptop-night-queue-20261022/night_lib.sh"
export NIGHT_DEADLINE=${NIGHT_DEADLINE:-$(( $(date +%s) + 43200 ))}
N=${NROUNDS:-14}; MAX=${MAXR:-20}; [ "$MAX" -lt "$N" ] && MAX=$N
[ $((N % 2)) = 0 ] || { echo "run_spread.sh: NROUNDS must be even (rounds 1 to N are whole palindrome pairs): $N" >&2; exit 1; }
T0=${CPUS%,*}; T1=${CPUS#*,}; export CPUS; export CS_FROM_RUN_AB=1   # run_one_spread.sh refuses the timed threads without it
export NUB_SCALE=${NUB_SCALE:-full}
UNITS=${STUDY_UNITS:-n_crudcell:AZPBEFGH}
O=${OUT:-ab3}; case $O in /*) ;; *) O=$H/$O;; esac; D=$O/ab; mkdir -p "$D" "$WORK"
nice -n 19 bash "$H/prep_spread.sh" all || exit $?
for a in $SPREAD_TREE_ARMS; do
  [ "$(cat "$BASE/x/$a.treesha")" = "$(nub_tree_sha "$BASE/x/$a")" ] || { echo "run_spread.sh: tree $a changed since prep_spread.sh: stop" >&2; exit 1; }
done
ID="variant spread $(for a in $ARMS_ALL; do printf '%s %s ' "$a" "$(nub_sha "$a")"; done)isolate $ISOLATE_ARGS units $UNITS cell_isolate $ISOLATE_ARGS_CELL"
if [ -s "$O/wheel.txt" ] && [ "$(cat "$O/wheel.txt")" != "$ID" ]; then echo "$O was started on other wheels ('$(cat "$O/wheel.txt")'), now '$ID': stop (use another OUT)" >&2; exit 1; fi
echo "$ID" > "$O/wheel.txt"
{
  for a in $ARMS_ALL; do t=$a; [ "$a" = Z ] && t=A; echo "arm $a = $(nub_ver "$a"): wheel sha256 $(nub_sha "$a") tree $(cat "$BASE/x/$t.treesha")"; done
  echo "Z = A again (the A/A control), same wheel and tree as A"
  echo "isolate arguments of unit n_crudcell (the cell's tpch1 heap, runner.py HEAP_BY_SCALE): $ISOLATE_ARGS_CELL"
  echo "python $PYV, numpy $NP (uv cache, --offline)"
  echo "scale $NUB_SCALE; cpus $CPUS; $(uname -r); $(grep -m1 'model name' /proc/cpuinfo)"
  echo "rounds 0..$N (cap $MAX); deadline $(date -d @"$NIGHT_DEADLINE" '+%F %T'); started $(date '+%F %T')"
  echo "units: $UNITS"
  echo "cgroup of this script: $(tr '\n' ' ' < /proc/self/cgroup)"
  for f in README.md bisect_ab.py run_spread.sh run_one_spread.sh score.py env.sh env-spread.sh prep_spread.sh spread-builds.tsv; do echo "file: $f $(sha256sum "$H/$f" | cut -d' ' -f1)"; done
  echo "registered round order (spread_perm of env-spread.sh; first arm runs first):"; for k in $(seq 0 "$MAX"); do echo "round $k: $(spread_perm "$k")"; done
} > "$O/arms.txt"
thr() { echo $(( $(cat /sys/devices/system/cpu/cpu$T0/thermal_throttle/core_throttle_total_time_ms) + $(cat /sys/devices/system/cpu/cpu$T1/thermal_throttle/core_throttle_total_time_ms) )); }
temp() { night_temp_c || echo 0; }   # by thermal-zone TYPE (night_lib.sh)
if [ -n "${NUB_SPREAD_FAKE:-}" ]; then thr() { echo 0; }; temp() { echo 60; }; fi   # fake runs (dry_spread.sh) have no thermal data: constant readings, so ab.py drops no pair for them
want() { [ -z "${NUB_UNITS:-}" ] || case " $NUB_UNITS " in *" $1 "*) return 0;; *) return 1;; esac; }
arms_of() { local e; for e in $UNITS; do [ "${e%%:*}" = "$1" ] && { echo "${e#*:}"; return; }; done; echo AZPBEFGH; }
timed_done() { local u=$1 k=$2 a n=0 t=0; for a in $(arms_of "$u" | grep -o .); do t=$((t + 1)); [ -s "$D/$u.$a.$k.txt" ] && [ -s "$D/$u.$a.$k.meta" ] && n=$((n + 1)); done; [ "$n" = "$t" ]; }
drop_unit() { local u=$1 k=$2 a; for a in $(arms_of "$u" | grep -o .); do mv -f "${D:?}/$u.$a.$k.txt" "${D:?}/$u.$a.$k.dropped" 2> /dev/null; rm -f "${D:?}/$u.$a.$k.meta"; done; }
sweep() { local f p u k; for f in "$D"/*.txt "$D"/*.meta; do [ -e "$f" ] || continue; p=$(basename "${f%.*}"); u=${p%%.*}; k=${p##*.}
  timed_done "$u" "$k" || { echo "$(date +%T) unit $u round $k incomplete from an earlier start: dropped"; drop_unit "$u" "$k"; }; done; }
last_round() { local f k m=-1 p; for f in "$D"/*.meta; do [ -e "$f" ] || continue; p=$(basename "${f%.meta}"); k=${p##*.}; [ "$k" -gt "$m" ] && m=$k; done; echo "$m"; }
analyse() { # score.py: ab.py figures, ab-score.md, ab.txt, weak.txt; under the lock when it is free (the queue may be timing), at low priority
  if night_take; then nice -n 19 uv run --no-project python -I "$H/score.py" "$O" > "$O/score.out" 2>&1; SCORE_RC=$?; night_release; else nice -n 19 uv run --no-project python -I "$H/score.py" "$O" > "$O/score.out" 2>&1; SCORE_RC=$?; fi; }
FAILS=0; SCORE_RC=0
timed() { # unit arm k: 0 done, 1 night_arm_gate gave up (drop the unit round); exits 1 after three runs in a row without CHECK ok
  local u=$1 arm=$2 k=$3 f=$D/$1.$2.$3 t0 p0 m0
  [ -s "$f.txt" ] && [ -s "$f.meta" ] && return 0
  night_arm_gate || return 1
  p0=$(temp); m0=$(thr); t0=$(date +%s.%N)
  "$H/run_one_spread.sh" "$u" "$arm" > "$f.txt" 2> "$f.err"
  echo "{\"t0\": $t0, \"t1\": $(date +%s.%N), \"pkg_c\": $p0, \"throttle_ms\": $(( $(thr) - m0 )), \"ncores\": 2}" > "$f.meta"
  if grep -a -q "^CHECK ok $u\$" "$f.txt"; then FAILS=0; else FAILS=$((FAILS + 1)); echo "$(date +%T) $u $arm round $k: no CHECK ok ($FAILS in a row; see $f.txt and $f.err)"; fi
  echo "$(date +%T) $u $arm round $k done"
  [ "$FAILS" -ge 3 ] && { echo "3 runs in a row without CHECK ok: stop; outputs in $D"; night_release; exit 1; }
  return 0; }
unit() { # unit k
  local u=$1 k=$2 a
  [ "$(arms_of "$u")" = AZPBEFGH ] || { echo "run_spread.sh: the registered order is for the arms AZPBEFGH, not '$(arms_of "$u")'" >&2; exit 1; }
  timed_done "$u" "$k" && return 0
  night_take || { echo "$(date +%T) deadline: $u round $k not started"; analyse; exit 75; }
  for a in $(spread_perm "$k" | grep -o .); do
    timed "$u" "$a" "$k" || { night_release; drop_unit "$u" "$k"; echo "$(date +%T) $u round $k dropped (deadline + 30 min)"; analyse; exit 75; }
  done
  night_release
  if [ "$k" = 0 ]; then for a in $(arms_of "$u" | grep -o .); do grep -a -q "^CHECK ok $u\$" "$D/$u.$a.0.txt" || echo "$(date +%T) WARNING round 0: $u arm $a has no CHECK ok (see $D/$u.$a.0.txt and .err)"; done; fi; }
round_all() { local e; for e in $UNITS; do want "${e%%:*}" && unit "${e%%:*}" "$1"; done; }
sweep
for k in $(seq 0 "$N"); do round_all "$k"; done
while :; do
  analyse
  case $SCORE_RC in
    0|5) break;;   # 5 = a gating figure is INVALID and none is WEAK: more rounds cannot help, ab-score.md says why
    3) ;;
    *) echo "score.py failed (rc $SCORE_RC): see $O/score.out"; exit 1;;
  esac
  a=$(last_round); [ "$a" -ge "$MAX" ] && break
  for k in $((a + 1)) $((a + 2)); do [ "$k" -le "$MAX" ] && round_all "$k"; done
done
echo "rounds 0..$(last_round); weak or invalid list ($O/weak.txt):"; cat "$O/weak.txt"; tail -n 3 "$O/ab-score.md"; echo ALLDONE
