#!/usr/bin/env bash
# gav triage 2026-11-29, second background chain, one thing at a time:
#   1. build two more bisect arms (main-line commits 320 and 900 of 1141 after A; same template library as every other arm)
#   2. one JFR recording of the stale mode on A and on B (evidence for the code path; not a timing claim)
#   3. time the stale mode on A, m320, parent of bb2b33a3cf, bb2b33a3cf, m900, B (confirm.sh, rounds 0..9)
#   4. rerun the sweep's own GavPlanCache.java, A against B, rounds 0..11, scored as run_ab.sh scores it
set -euo pipefail
BS=$HOME/build-scratch; ME=$BS/gavtriage-scripts
REPOS=$HOME/repos/humemai/mmdbbench/.notes/bench/repros
CONFIRM=$REPOS/regr-confirm-7b587f73bf-20261129/confirm.sh
SW=$REPOS/regression-sweep-66e6cadca0-20261021
OUT=$REPOS/gav-triage-20261129
R=$HOME/repos/humemai/arcadedb
export TEMPLATE_LIB=$BS/jars-964f2838e1/arcadedb-lib
LA=$BS/tb-lib/0f3bb2238c/arcadedb-lib; LB=$BS/tb-lib/7b587f73bf/arcadedb-lib
CHAIN=$(git -C "$R" rev-list --first-parent --reverse 0f3bb2238c..7b587f73bf)
MID=()
for n in 320 900; do
  full=$(printf '%s\n' "$CHAIN" | sed -n "${n}p"); s=${full:0:10}
  echo "$(date +%T) build m$n = $s $(git -C "$R" log -1 --format='%cs %s' "$full")"
  if NEED_GB=7 JOB_MEM_GB=8 bash "$REPOS/../tools/quiet_build.sh" bash "$ME/build.sh" "$s"; then MID+=("m$n=$BS/gavtriage-lib/$s/arcadedb-lib"); else echo "BUILD FAILED m$n, arm left out"; fi
done
mkdir -p "$OUT/profile-stale-jdk25"
for arm in A B; do
  lib=$LA; [ $arm = B ] && lib=$LB
  echo "$(date +%T) JFR $arm"
  CORES=6-7 NICE=0 XMX=2g MEM=3g TMO=900 GATE_WAIT=1800 ODIR="$OUT/profile-stale-jdk25" JVMFLAGS="-XX:StartFlightRecording=filename=/o/$arm.jfr,settings=profile,dumponexit=true" \
    "$SW/run1.sh" "$ME/GavTriage.java" "$lib" 25 "$OUT/profile-stale-jdk25/$arm.run" stale > /dev/null 2>&1 || echo "profile run $arm failed"
  for view in hot-methods allocation-by-class gc; do
    docker run --rm --user "$(id -u):$(id -g)" -v "$OUT/profile-stale-jdk25:/o" eclipse-temurin:25-jdk jfr view --width 170 "$view" "/o/$arm.jfr" > "$OUT/profile-stale-jdk25/$arm.$view.txt" 2>&1 || echo "jfr view $view $arm failed"
  done
done
P=$BS/gavtriage-lib/888934239b/arcadedb-lib; F=$BS/gavtriage-lib/bb2b33a3cf/arcadedb-lib
echo "$(date +%T) == bisect stale: A ${MID[*]%%=*} P F B"
PARGS=stale NIGHT_DEADLINE=$(( $(date +%s) + 6 * 3600 )) bash "$CONFIRM" "$OUT/bisect-stale-jdk25" "$ME/GavTriage.java" 25 9 "A=$LA" "${MID[0]}" "P=$P" "F=$F" "${MID[@]:1}" "B=$LB"
echo "$(date +%T) == rerun GavPlanCache A/B"
G=$OUT/rerun-gavplancache-jdk25
bash "$CONFIRM" "$G" "$REPOS/gav-lifecycle-20261010/GavPlanCache.java" 25 11 "old=$LA" "new=$LB"
for t in "$G"/*.txt; do [ -e "${t%.txt}.orig" ] || uv run --no-project python -I "$SW/canon.py" "$t"; done
env -u AB_COLS uv run --no-project python "$SW/ab_jsonl.py" "$G"
: > "$G/ab-verdicts.log"
while IFS=$'\t' read -r i key; do
  printf '%s' "$key" | grep -qE 'after READY again' || continue
  echo "== $key" >> "$G/ab-verdicts.log"
  uv run --no-project python "$REPOS/../tools/ab.py" "$G/jsonl/$i.jsonl" --noise "$BS/laptop_noise.jsonl" >> "$G/ab-verdicts.log" 2>&1
done < "$G/jsonl/keys.txt"
echo "$(date +%T) STAGE2 DONE"
