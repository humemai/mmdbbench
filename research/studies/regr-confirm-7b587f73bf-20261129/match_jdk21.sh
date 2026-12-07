#!/usr/bin/env bash
# REMOVE WHEN: the 26.12.1 pre-release regression triage is closed. match_jdk21.sh: SqlMatchWhile.java on JDK 21 for the parent
# of upstream #11503, the merge, and current main (the JDK 25 run of the same arms is final-match-jdk25). Rounds 0..7.
set -u
H=$(cd "$(dirname "$0")" && pwd); T=$HOME/build-scratch/tb-lib
bash "$H/confirm.sh" "$H/final-match-jdk21" "$H/SqlMatchWhile.java" 21 7 parent=$T/77dc93d5b3/arcadedb-lib merge=$T/8964e4f3ce/arcadedb-lib main=$T/185333f068/arcadedb-lib || exit 1
python3 -I "$H/score_confirm.py" "$H/final-match-jdk21" parent merge main > "$H/final-match-jdk21.score.txt" 2>&1
echo "ALLDONE match_jdk21"
