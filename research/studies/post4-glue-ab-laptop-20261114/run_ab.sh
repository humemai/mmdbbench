#!/usr/bin/env bash
# REMOVE WHEN: the post4-glue-ab-laptop study (README.md here) is finished and its verdict is folded into the post4 release record.
# run_ab.sh (timed): the released 26.11.1.post3 wheel (A), the post4 candidate wheel (B; the integration pair, or with GLUE_CAND=<PR> the CI-built wheel of that one branch) and A again (Z, the A/A control) of each backend, native against native and JVM against JVM. One UNIT round = one fresh process per arm (post4_ab.py),
# under ONE hold of the shared timed lock (night_lib.sh night_take/night_release). night_arm_gate (DECISIONS #214) runs before every timed arm: night_gate, then the arms after the first wait until the package is within 2 C of the first arm's start temperature (at most NIGHT_COOL_CAP_S, default 120 s).
# Arm order inside a unit: the arm string ("ABZ") rotated by (k/2) positions and REVERSED on odd rounds (ABBA over two rounds); round 0 is dropped by ab.py (warm-up). Ratios are B/A and Z/A (time per operation, below 1 = B faster).
# REFUSES TO START (exit 4) while any candidate line of env.sh is still FILL_ME, when a candidate file is missing or has another sha256, or when it is the released post2 file. It also refuses (exit 1) when a script of SHA256SUMS changed since it was written, or when an unpacked tree changed since prep.sh.
# Plan (README section 5): rounds 0..NROUNDS (default 12); then +2 rounds at a time ONLY while score.py says a gating figure (target or guard) is WEAK or INVALID, at most round MAXR (default 20). No round is added because a result looks close.
# Deadline: no unit starts after $NIGHT_DEADLINE (the queue's; by hand without one: now + 12 h); a unit that cannot finish by DEADLINE + 30 min is deleted whole and the script exits 75. At every start a unit with only some of its runs finished is deleted too. Finished runs are skipped, so the study resumes over several nights.
# Exit 0 = ALLDONE (read ab-score.md: it says whether anything is weak or invalid at the cap), 75 = paused, 1 = refused (a tree, a script or the OUT directory's wheels changed), 3 consecutive runs without CHECK ok, or score.py crashed; 4 = candidate not ready.
# Env: OUT (default ab, relative to this folder), NROUNDS, MAXR, CPUS (default 6,7; untimed dry run 14,15), NIGHT_DRY=1 (no gates), NIGHT_LOCK (dry run: a throwaway), GLUE_SCALE (full | smoke),
#      GLUE_UNITS (space separated unit names, dry run only), GLUE_SMOKE_NOCAND=1 (untimed dry run only, needs NIGHT_DRY=1 and CPUS other than 6,7: the B arm runs the released tree, no candidate needed).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1
if [ -n "${GLUE_CANARY_ONLY:-}" ]; then   # README amendment 7: the CANARY, n_g_l1 alone (the l1tpc command shapes, where a native build draw shows first), 6 rounds; a SCREEN, not a verdict: its last line is CANARY VERDICT
  case " $BACKENDS " in *" native "*) ;; *) echo "run_ab.sh: GLUE_CANARY_ONLY needs a candidate with a native wheel: refusing" >&2; exit 4;; esac
  UNITS="n_g_l1:ABZ"; BACKENDS=native
fi
SMOKE=
if [ -n "${GLUE_SMOKE_NOCAND:-}" ]; then
  { [ -n "${NIGHT_DRY:-}" ] && [ "${CPUS:-6,7}" != 6,7 ]; } || { echo "run_ab.sh: GLUE_SMOKE_NOCAND is for untimed dry runs only (NIGHT_DRY=1 and CPUS other than 6,7): refusing" >&2; exit 4; }
  SMOKE=1; export GLUE_B_IS_A=1
elif [ -n "${GLUE_AA:-}" ]; then   # the A/A STUDY: B runs the released tree, timed, on the timed cores through this script only; every ratio must be about 1.00 (README section 8): it validates the figures, the probes and the scorer before any candidate exists
  { [ -z "${GLUE_CAND:-}" ] && [ "${CPUS:-6,7}" = 6,7 ]; } || { echo "run_ab.sh: GLUE_AA is the integration-shaped A/A study on the timed cores (no GLUE_CAND): refusing" >&2; exit 4; }
  ( cd "$H" && sha256sum -c --quiet SHA256SUMS ) || { echo "run_ab.sh: a script changed since SHA256SUMS was written: stop" >&2; exit 1; }
  export GLUE_B_IS_A=1
else
  if ! prob=$(glue_candidate_check); then printf 'run_ab.sh: REFUSING TO START, the candidate is not ready:\n%s\n' "$prob" >&2; exit 4; fi
  ( cd "$H" && sha256sum -c --quiet SHA256SUMS ) || { echo "run_ab.sh: a script changed since SHA256SUMS was written (a rule or harness change after registration is a new study or a dated amendment with a new SHA256SUMS: DECISIONS #240 point 8): stop" >&2; exit 1; }
fi
. "$H/../laptop-night-queue-20261022/night_lib.sh"
export NIGHT_DEADLINE=${NIGHT_DEADLINE:-$(( $(date +%s) + 43200 ))}
if [ -n "${GLUE_CANARY_ONLY:-}" ]; then N=${NROUNDS:-5}; MAX=${MAXR:-5}; else N=${NROUNDS:-12}; MAX=${MAXR:-20}; fi; [ "$MAX" -lt "$N" ] && MAX=$N
CPUS=${CPUS:-6,7}; T0=${CPUS%,*}; T1=${CPUS#*,}; export CPUS; export CS_FROM_RUN_AB=1   # run_one.sh refuses cores 6,7 without it
export GLUE_SCALE=${GLUE_SCALE:-full}
PFX=cand; [ -z "${GLUE_CANARY_ONLY:-}" ] || PFX=canary
O=${OUT:-${GLUE_CAND:+$PFX-$GLUE_CAND}}; O=${O:-ab}; case $O in /*) ;; *) O=$H/$O;; esac; D=$O/ab; mkdir -p "$D" "$WORK"
[ -z "${GLUE_CANARY_ONLY:-}" ] || echo "canary-only: unit n_g_l1, rounds 0..$N; stop rule: B/A of an l1 command figure outside [0.90, 1.10] means rebuild the same commit in CI before the full run (README amendment 7)" > "$O/canary.txt"
if [ -n "$SMOKE" ] || [ -n "${GLUE_AA:-}" ]; then
  nice -n 19 bash "$H/prep.sh" A || exit 1
  CAND_NOTE="DRY RUN or A/A STUDY: the B arm runs the released tree (no candidate)"
  TREES="A-native A-jvm"
  BACKENDS="native jvm"
else
  nice -n 19 bash "$H/prep.sh" all || exit $?
  CAND_NOTE="B native $GLUE_B_NATIVE_WHL sha256 $GLUE_B_NATIVE_SHA256; B jvm $GLUE_B_JVM_WHL sha256 $GLUE_B_JVM_SHA256; candidate commit $GLUE_B_COMMIT; CI runs $GLUE_B_CI_RUNS"
  TREES="A-native A-jvm"; for be in $BACKENDS; do TREES="$TREES B-$be"; done
fi
for nm in $TREES; do
  [ "$(cat "$BASE/x/$nm.treesha")" = "$(glue_tree_sha "$BASE/x/$nm")" ] || { echo "run_ab.sh: tree $nm changed since prep.sh: stop" >&2; exit 1; }
done
ID="A native $SHA_A_native A jvm $SHA_A_jvm ${CAND_NOTE}"
if [ -s "$O/wheel.txt" ] && [ "$(cat "$O/wheel.txt")" != "$ID" ]; then echo "$O was started on another pair ('$(cat "$O/wheel.txt")'), now '$ID': stop (use another OUT)" >&2; exit 1; fi
echo "$ID" > "$O/wheel.txt"
{
  echo "A (and Z): native = $A_NATIVE_NOTE, sha256 $SHA_A_native tree $(cat "$BASE/x/A-native.treesha"); jvm = released 26.11.1.post3 (PyPI), sha256 $SHA_A_jvm tree $(cat "$BASE/x/A-jvm.treesha")"
  echo "B = $CAND_NOTE"
  [ -n "$SMOKE" ] || for be in $BACKENDS; do echo "B tree $be: $(cat "$BASE/x/B-$be.treesha")"; done
  echo "mode: $([ -n "${GLUE_AA:-}" ] && echo "A/A STUDY (B = the released tree)" || { [ -n "${GLUE_CAND:-}" ] && echo "per-candidate PR #$GLUE_CAND (GLUE_CAND_PRS=$GLUE_CAND_PRS)" || echo integration; })"
  echo "heap: JVM $HEAP_NOTE_J; native $HEAP_NOTE_N"
  echo "python $PYV, numpy $NP, pyarrow $PA, pandas $PD, JPype1 $JP (JVM arms only)"
  echo "scale $GLUE_SCALE; cpus $CPUS; $(uname -r); $(grep -m1 'model name' /proc/cpuinfo)"
  echo "rounds 0..$N (cap $MAX); deadline $(date -d @"$NIGHT_DEADLINE" '+%F %T'); started $(date '+%F %T')"
  echo "units: $UNITS"
  echo "cgroup of this script: $(tr '\n' ' ' < /proc/self/cgroup)"
  for f in README.md post4_ab.py run_ab.sh run_one.sh score.py env.sh prep.sh figures.tsv dry.sh estimate.py; do echo "file: $f $(sha256sum "$H/$f" | cut -d' ' -f1)"; done
} > "$O/arms.txt"
thr() { echo $(( $(cat /sys/devices/system/cpu/cpu$T0/thermal_throttle/core_throttle_total_time_ms) + $(cat /sys/devices/system/cpu/cpu$T1/thermal_throttle/core_throttle_total_time_ms) )); }
temp() { night_temp_c || echo 0; }   # by thermal-zone TYPE (night_lib.sh)
want() { [ -z "${GLUE_UNITS:-}" ] || case " $GLUE_UNITS " in *" $1 "*) return 0;; *) return 1;; esac; }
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
  [ "$FAILS" -ge 3 ] && [ -z "$SMOKE" ] && { echo "3 runs in a row without CHECK ok: stop; outputs in $D"; night_release; exit 1; }   # a DRY run (GLUE_SMOKE_NOCAND) never stops here: it runs every unit so that one cycle shows every problem (dry.sh lists them)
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
probe() { # untimed, once per unit and arm A and B: post4_ab.py --probe under the spy, smoke scale; its PATHCHECK lines are read by score.py (PATH-FAIL / INVALID); finished probes are skipped on a resume
  local e u a f; mkdir -p "$O/probe"
  for e in $UNITS; do u=${e%%:*}; want "$u" || continue
    for a in A B; do f=$O/probe/$u.$a.txt
      { [ -s "$f" ] && grep -a -q "^CHECK ok $u\$" "$f"; } && continue
      GLUE_PROBE=1 "$H/run_one.sh" "$u" "$a" > "$f" 2> "$O/probe/$u.$a.err"
      grep -a -E "^(ERR|PATHCHECK .* FAIL)" "$f" | head -5 | sed "s/^/$(date +%T) probe $u $a: /"
    done
  done; }
for e in $UNITS; do want "${e%%:*}" && echo "${e%%:*}"; done > "$O/units.txt"
sweep
if night_take; then probe; night_release; else echo "$(date +%T) deadline: probes not started"; exit 75; fi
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
[ -z "${GLUE_CANARY_ONLY:-}" ] || { grep -a '^CANARY VERDICT' "$O/ab-score.md" || echo "CANARY VERDICT: none (score.py wrote no canary line: read $O/score.out)"; }
