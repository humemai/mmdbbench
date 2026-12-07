#!/usr/bin/env bash
# REMOVE WHEN: the 26.12.1 pre-release regression triage is closed. Follow-up to run.sh: CypherMinWindows.java in both modes (alone,
# after-sql) for 26.11.1, the sweep's B, the base of PR #13762 and its head, through the triage confirm.sh (cores 6,7, warm-up
# round 0 and 11 rounds, arm order reversed on odd rounds), JDK 21 first, then 25. One run at a time.
set -u
H=$HOME/build-scratch/cymin-scripts
R=$HOME/repos/humemai/mmdbbench/.notes/bench/repros
O=$R/cypher-min-range-20261129
C=$R/regr-confirm-7b587f73bf-20261129
T=$HOME/build-scratch/tb-lib
ARMS=("rel=$T/0f3bb2238c/arcadedb-lib" "B=$T/7b587f73bf/arcadedb-lib" "base=$T/185333f068/arcadedb-lib" "pr=$T/99587e8213/arcadedb-lib")
score() { # score STUDY REF LABEL...
  local d=$1 ref=$2; shift 2
  uv run --no-project python -I "$C/score_confirm.py" "$O/$d" "$ref" "$@" > "$O/$d.score-$ref.txt" || { echo "score failed: $d $ref"; exit 1; }
}
for jdk in 21 25; do
  for mode in alone after-sql; do
    d=win-$mode-jdk$jdk
    PARGS="$mode" bash "$C/confirm.sh" "$O/$d" "$H/CypherMinWindows.java" "$jdk" 11 "${ARMS[@]}" >> "$O/$d.log" 2>&1 || { echo "confirm failed: $d"; tail -5 "$O/$d.log"; exit 1; }
    score "$d" base pr
    score "$d" rel B base pr
    echo "$(date +%T) $d scored"
  done
done
echo "RUN2 COMPLETE"
