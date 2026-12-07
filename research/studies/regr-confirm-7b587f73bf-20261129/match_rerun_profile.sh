#!/usr/bin/env bash
# REMOVE WHEN: the 26.12.1 pre-release regression triage is closed. match_rerun_profile.sh: 1. two replacement rounds (8, 9) for
# the traversal bisect (round 4 started 14 C hotter on one arm, in the window of another session's unit test), 2. the untimed
# allocation and sample profile of the parent and the #11501 merge (MatchProfile.java), 3. rescoring.
set -u
H=$(cd "$(dirname "$0")" && pwd); R=$(dirname "$H"); T=$HOME/build-scratch/tb-lib
ARMS=(rel=$T/0f3bb2238c/arcadedb-lib parent=$T/77dc93d5b3/arcadedb-lib merge=$T/8964e4f3ce/arcadedb-lib main=$T/185333f068/arcadedb-lib)
PARGS="200000 5 100" bash "$H/confirm.sh" "$H/final-traverse-jdk25" "$R/traverse-cost/TraverseCost.java" 25 9 "${ARMS[@]}" || exit 1
mkdir -p "$H/profile"
for a in "parent=$T/77dc93d5b3/arcadedb-lib" "merge=$T/8964e4f3ce/arcadedb-lib" "main=$T/185333f068/arcadedb-lib"; do
  CORES=6-7 NICE=0 XMX=2g MEM=3g TMO=900 "$R/regression-sweep-66e6cadca0-20261021/run1.sh" "$H/MatchProfile.java" "${a#*=}" 25 "$H/profile/${a%%=*}" || exit 1
  echo "$(date +%T) profile ${a%%=*} done"
done
python3 -I "$H/score_confirm.py" "$H/final-traverse-jdk25" parent merge main rel > "$H/final-traverse-jdk25.score.txt" 2>&1
echo "ALLDONE match_rerun_profile"
