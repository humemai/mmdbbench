#!/usr/bin/env bash
# REMOVE WHEN: the 26.12.1 pre-release regression triage is closed. match_step2.sh: where is the second traversal step (SQL
# TRAVERSE and SQL MATCH, after upstream #11501)? Candidates: #12577 (TRAVERSE frontier charged to the heap budget, 11-20) and
# #12944 (a MATCH hop checks the pattern's type, bucket and rid, 11-27), each against its first parent, between the 11-19 build
# and the sweep's B. The sweep's TraverseCost.java, JDK 25, rounds 0..7.
set -u
H=$(cd "$(dirname "$0")" && pwd); R=$(dirname "$H"); T=$HOME/build-scratch/tb-lib; B=$HOME/build-scratch
bash "$H/build_arms.sh" 6e38abbc71 1747c4d010 94766ff546 84001eb123 || exit 1
ARMS=(m1119=$B/jars-964f2838e1/arcadedb-lib p12577=$T/6e38abbc71/arcadedb-lib c12577=$T/1747c4d010/arcadedb-lib p12944=$T/94766ff546/arcadedb-lib c12944=$T/84001eb123/arcadedb-lib B=$T/7b587f73bf/arcadedb-lib)
PARGS="200000 5 100" bash "$H/confirm.sh" "$H/step2-traverse-jdk25" "$R/traverse-cost/TraverseCost.java" 25 7 "${ARMS[@]}" || exit 1
python3 -I "$H/score_confirm.py" "$H/step2-traverse-jdk25" m1119 p12577 c12577 p12944 c12944 B > "$H/step2-traverse-jdk25.score.txt" 2>&1
python3 -I "$H/score_confirm.py" "$H/step2-traverse-jdk25" p12577 c12577 > "$H/step2-pair12577.score.txt" 2>&1
python3 -I "$H/score_confirm.py" "$H/step2-traverse-jdk25" p12944 c12944 > "$H/step2-pair12944.score.txt" 2>&1
echo "ALLDONE match_step2"
