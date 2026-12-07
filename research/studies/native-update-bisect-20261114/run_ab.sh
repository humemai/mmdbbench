#!/usr/bin/env bash
# REMOVE WHEN: the native-update-bisect study (README.md here) is finished and its verdict is folded into ArcadeData/arcadedb-python#400.
# run_ab.sh (timed): the native wheels 26.11.1 (A), the post1 stand-in (B), 26.11.1.post2 (C), 26.11.1.post3 (D) and A again (Z, the A/A control) on the unit n_crudcell (README amendment 2026-11-14: the first run, OUT=ab, ran n_crud and n_crud1k and is finished; this run is OUT=ab2). One UNIT round = one fresh process per arm (bisect_ab.py),
# under ONE hold of the shared timed lock (night_lib.sh night_take/night_release). night_arm_gate (DECISIONS #214) runs before every timed arm: night_gate, then the arms after the first wait until the package is within 2 C of the first arm's start temperature (at most NIGHT_COOL_CAP_S, default 120 s).
# Arm order inside a unit: the arm string ("ABCDZ") rotated by (k/2) positions and REVERSED on odd rounds, so every pair of arms runs in both orders in every block of two rounds (pairwise ABBA); round 0 is dropped by ab.py (warm-up). Ratios are X/A (time per operation, below 1 = X faster).
# REFUSES TO START (exit 4) while a tree pin of env.sh is FILL_TREE or a wheel is missing (fetch.sh first); exit 1 when a wheel or a tree differs from its pin, when a script of SHA256SUMS changed since it was written, or when an unpacked tree changed since prep.sh.
# Plan (README section 4): rounds 0..NROUNDS (default 12); then +2 rounds at a time ONLY while score.py says a gating figure is WEAK, at most round MAXR (default 20). No round is added because a result looks close. INVALID is never topped up (rc 5 of score.py).
# Deadline: no unit starts after $NIGHT_DEADLINE (the queue's; by hand without one: now + 12 h); a unit that cannot finish by DEADLINE + 30 min is deleted whole and the script exits 75. At every start a unit round with only some of its runs finished is deleted too. Finished runs are skipped, so the study resumes over several nights.
# Exit 0 = ALLDONE (read ab-score.md: it says whether anything is weak or invalid at the cap), 75 = paused, 1 = refused or 3 consecutive runs without CHECK ok or score.py crashed; 4 = wheels not ready.
# Env: OUT (default ab2, relative to this folder), NROUNDS, MAXR, CPUS (default 6,7; untimed dry run 14,15), NIGHT_DRY=1 (no gates), NIGHT_LOCK (dry run: a throwaway), NUB_SCALE (full | smoke), NUB_UNITS (space separated unit names, dry run only), STUDY_UNITS (space separated unit:arms entries, dry run only; the default is n_crudcell:ABCDZ, the units known are n_crud, n_crud1k, n_crudcell), SCORE_NOISE=none (dry run).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1
CPUS=${CPUS:-6,7}
if [ "$CPUS" = 6,7 ]; then
  [ -z "${NUB_UNITS:-}" ] || { echo "run_ab.sh: NUB_UNITS is for untimed dry runs only: refusing on the timed cores" >&2; exit 4; }
  [ -z "${STUDY_UNITS:-}" ] || { echo "run_ab.sh: STUDY_UNITS is for untimed dry runs only: refusing on the timed cores" >&2; exit 4; }
  [ "${NUB_SCALE:-full}" = full ] || { echo "run_ab.sh: NUB_SCALE=${NUB_SCALE} is for untimed dry runs only: refusing on the timed cores" >&2; exit 4; }
fi
( cd "$H" && sha256sum -c --quiet SHA256SUMS ) || { echo "run_ab.sh: a script changed since SHA256SUMS was written (a rule or harness change after registration is a new study or a dated README amendment with a new SHA256SUMS): stop" >&2; exit 1; }
. "$H/../laptop-night-queue-20261022/night_lib.sh"
export NIGHT_DEADLINE=${NIGHT_DEADLINE:-$(( $(date +%s) + 43200 ))}
N=${NROUNDS:-12}; MAX=${MAXR:-20}; [ "$MAX" -lt "$N" ] && MAX=$N
T0=${CPUS%,*}; T1=${CPUS#*,}; export CPUS; export CS_FROM_RUN_AB=1   # run_one.sh refuses cores 6,7 without it
export NUB_SCALE=${NUB_SCALE:-full}
UNITS=${STUDY_UNITS:-n_crudcell:ABCDZ}   # the first run (OUT=ab) ran "n_crud:ABCDZ n_crud1k:ABCDZ"; its wheel.txt has no units, so this script refuses to continue in ab/
O=${OUT:-ab2}; case $O in /*) ;; *) O=$H/$O;; esac; D=$O/ab; mkdir -p "$D" "$WORK"
nice -n 19 bash "$H/prep.sh" all || exit $?
for a in A B C D; do
  [ "$(cat "$BASE/x/$a.treesha")" = "$(nub_tree_sha "$BASE/x/$a")" ] || { echo "run_ab.sh: tree $a changed since prep.sh: stop" >&2; exit 1; }
done
ID="A $SHA_A B $SHA_P1 C $SHA_P2 D $SHA_P3 isolate $ISOLATE_ARGS units $UNITS cell_isolate $ISOLATE_ARGS_CELL"
if [ -s "$O/wheel.txt" ] && [ "$(cat "$O/wheel.txt")" != "$ID" ]; then echo "$O was started on other wheels ('$(cat "$O/wheel.txt")'), now '$ID': stop (use another OUT)" >&2; exit 1; fi
echo "$ID" > "$O/wheel.txt"
{
  for a in A B C D; do echo "arm $a = $(nub_ver $a): wheel sha256 $(nub_sha $a) tree $(cat "$BASE/x/$a.treesha")"; done
  echo "Z = A again (the A/A control), same wheel and tree as A"
  echo "isolate arguments (the paper cell's, relaxed durability class): $ISOLATE_ARGS"
  echo "isolate arguments of unit n_crudcell (the cell's tpch1 heap, runner.py HEAP_BY_SCALE): $ISOLATE_ARGS_CELL"
  echo "python $PYV, numpy $NP (uv cache, --offline)"
  echo "scale $NUB_SCALE; cpus $CPUS; $(uname -r); $(grep -m1 'model name' /proc/cpuinfo)"
  echo "rounds 0..$N (cap $MAX); deadline $(date -d @"$NIGHT_DEADLINE" '+%F %T'); started $(date '+%F %T')"
  echo "units: $UNITS"
  echo "cgroup of this script: $(tr '\n' ' ' < /proc/self/cgroup)"
  for f in README.md bisect_ab.py run_ab.sh run_one.sh score.py env.sh prep.sh prs-between.txt; do echo "file: $f $(sha256sum "$H/$f" | cut -d' ' -f1)"; done
} > "$O/arms.txt"
thr() { echo $(( $(cat /sys/devices/system/cpu/cpu$T0/thermal_throttle/core_throttle_total_time_ms) + $(cat /sys/devices/system/cpu/cpu$T1/thermal_throttle/core_throttle_total_time_ms) )); }
temp() { night_temp_c || echo 0; }   # by thermal-zone TYPE (night_lib.sh)
want() { [ -z "${NUB_UNITS:-}" ] || case " $NUB_UNITS " in *" $1 "*) return 0;; *) return 1;; esac; }
arms_of() { local e; for e in $UNITS; do [ "${e%%:*}" = "$1" ] && { echo "${e#*:}"; return; }; done; echo AB; }
perm() { local a=$1 k=$2 s r; s=$(( (k / 2) % ${#a} )); r="${a:s}${a:0:s}"; [ $((k % 2)) = 1 ] && r=$(printf '%s' "$r" | rev); echo "$r"; }
timed_done() { local u=$1 k=$2 a n=0 t=0; for a in $(arms_of "$u" | grep -o .); do t=$((t + 1)); [ -s "$D/$u.$a.$k.txt" ] && [ -s "$D/$u.$a.$k.meta" ] && n=$((n + 1)); done; [ "$n" = "$t" ]; }
drop_unit() { local u=$1 k=$2 a; for a in $(arms_of "$u" | grep -o .); do mv -f "${D:?}/$u.$a.$k.txt" "${D:?}/$u.$a.$k.dropped" 2> /dev/null; rm -f "${D:?}/$u.$a.$k.meta"; done; }
sweep() { local f p u k; for f in "$D"/*.txt "$D"/*.meta; do [ -e "$f" ] || continue; p=$(basename "${f%.*}"); u=${p%%.*}; k=${p##*.}
  timed_done "$u" "$k" || { echo "$(date +%T) unit $u round $k incomplete from an earlier start: dropped"; drop_unit "$u" "$k"; }; done; }
last_round() { local f k m=-1 p; for f in "$D"/*.meta; do [ -e "$f" ] || continue; p=$(basename "${f%.meta}"); k=${p##*.}; [ "$k" -gt "$m" ] && m=$k; done; echo "$m"; }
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
