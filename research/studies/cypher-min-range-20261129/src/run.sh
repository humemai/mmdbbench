#!/usr/bin/env bash
# REMOVE WHEN: the 26.12.1 pre-release regression triage is closed. Warmed openCypher min-with-range: 26.11.1 (rel), the parent
# and merge of #11880, the sweep's B, the base of PR #13762 and its head. 1. plans and method counts (JDK 25, not a timing);
# 2. the triage's SqlRangeSteady.java unchanged and 3. CypherMinSteady.java, through the triage confirm.sh (shared timed lock and
# gates, cores 6,7, warm-up round 0 and 11 rounds, arm order reversed on odd rounds), JDK 21 first, then 25. One run at a time.
set -u
H=$HOME/build-scratch/cymin-scripts
R=$HOME/repos/humemai/mmdbbench/.notes/bench/repros
O=$R/cypher-min-range-20261129
C=$R/regr-confirm-7b587f73bf-20261129
SW=$R/regression-sweep-66e6cadca0-20261021
T=$HOME/build-scratch/tb-lib
ARMS=("rel=$T/0f3bb2238c/arcadedb-lib" "parent=$T/0e82385d13/arcadedb-lib" "merge=$T/cbd7860f44/arcadedb-lib"
  "B=$T/7b587f73bf/arcadedb-lib" "base=$T/185333f068/arcadedb-lib" "pr=$T/99587e8213/arcadedb-lib")
mkdir -p "$O/count"
for a in "${ARMS[@]}"; do
  f=$O/count/${a%%=*}
  [ -s "$f.txt" ] && continue
  flock "$HOME/build-scratch/laptop-timed.lock" env CORES=6-7 NICE=0 XMX=2g MEM=3g "$SW/run1.sh" "$H/CypherMinStarts.java" "${a#*=}" 25 "$f" || { echo "count failed: ${a%%=*}"; exit 1; }
  echo "$(date +%T) count ${a%%=*} done"
done
score() { # score STUDY REF LABEL...
  local d=$1 ref=$2; shift 2
  uv run --no-project python -I "$C/score_confirm.py" "$O/$d" "$ref" "$@" > "$O/$d.score-$ref.txt" || { echo "score failed: $d $ref"; exit 1; }
}
for jdk in 21 25; do
  for study in "steady:$C/SqlRangeSteady.java" "iso:$H/CypherMinSteady.java"; do
    d=${study%%:*}-jdk$jdk
    bash "$C/confirm.sh" "$O/$d" "${study#*:}" "$jdk" 11 "${ARMS[@]}" >> "$O/$d.log" 2>&1 || { echo "confirm failed: $d"; tail -5 "$O/$d.log"; exit 1; }
    score "$d" base pr
    score "$d" parent merge
    score "$d" rel parent merge B base pr
    echo "$(date +%T) $d scored"
  done
done
echo "RUN COMPLETE"
