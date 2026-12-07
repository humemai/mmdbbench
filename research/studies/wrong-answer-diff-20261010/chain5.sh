#!/usr/bin/env bash
# REMOVE WHEN: this hunt (wrong-answer-diff-20261010) is closed.
cd "$(dirname "$0")"
while ! grep -q "CHAIN4 DONE" logs/chain4.log; do sleep 20; done
export SRC=src2
for a in "main 25" "prev 25" "main 21"; do TAG=hubloops8000 ./run.sh $a ScaleGraphDiff hubloops 8000 5; done
JOPTS_EXTRA="-Dbatch=true" TAG=hubloops8000batch ./run.sh main 25 ScaleGraphDiff hubloops 8000 6
echo CHAIN5 DONE
