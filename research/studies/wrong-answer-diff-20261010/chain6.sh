#!/usr/bin/env bash
# REMOVE WHEN: this hunt (wrong-answer-diff-20261010) is closed.
cd "$(dirname "$0")"
export SRC=src2
for a in "main 25" "prev 25" "main 21"; do
  for s in 2 3 4; do TAG=n3000s$s ./run.sh $a LsqbScale all 3000 $s; done
  TAG=n6000s5 ./run.sh $a LsqbScale all 6000 5
done
echo CHAIN6 DONE
