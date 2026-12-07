#!/usr/bin/env bash
# REMOVE WHEN: this hunt (wrong-answer-diff-20261010) is closed.
# star at 20000 persons costs minutes per arm (the triangle count expands the hub's 20000 neighbours pairwise), so the star shape runs at 3000.
cd "$(dirname "$0")"
export SRC=src2 JOPTS_EXTRA="-Dharness=/w/harness20k"
S=zipf,dupes,unicode,sparse,noedges,empty,harness
for a in "main 25" "prev 25" "main 21"; do
  TAG=n20000s2 ./run.sh $a ScaleGraphDiff $S 20000 2
  TAG=star3000 ./run.sh $a ScaleGraphDiff star 3000 2
done
for a in "main 25" "main 21"; do
  TAG=n5000s3 ./run.sh $a ScaleGraphDiff zipf,dupes,unicode,sparse,noedges,empty 5000 3
done
echo CHAIN2 DONE
