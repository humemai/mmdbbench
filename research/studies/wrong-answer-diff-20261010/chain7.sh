#!/usr/bin/env bash
# REMOVE WHEN: this hunt (wrong-answer-diff-20261010) is closed.
cd "$(dirname "$0")"
export SRC=src2 JOPTS_EXTRA="-Dbatch=true"
for a in "main 25" "prev 25" "main 21"; do
  for s in 7 8; do TAG=batch3000s$s ./run.sh $a LsqbScale all 3000 $s; done
done
echo CHAIN7 DONE
