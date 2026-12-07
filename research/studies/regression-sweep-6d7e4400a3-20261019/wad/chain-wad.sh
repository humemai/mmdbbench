#!/usr/bin/env bash
# chain-wad.sh: the 2026-10-10 wrong-answer differential programs (independent Java and DuckDB oracles) on new seeds: main = N (af98f36528), prev = O (89100cb279, the control).
# Cores 14-15 nice 19, one container at a time. JDK 25 (N and O) and 21 (N). Graph and LSQB programs first, then the documents / time series batch. Run under taskset -c 10-11.
cd "$(dirname "$0")"
export SRC=src
O="-Dseed0=1000"
for a in "main 25" "prev 25" "main 21"; do
  JOPTS_EXTRA="$O" TAG=s1001-1200 ./run.sh $a GraphLaneDiff 200 4
  TAG=s3001-3060 ./run.sh $a GraphDiff3 3001 3060
  JOPTS_EXTRA="$O" TAG=s1001-1100 ./run.sh $a LsqbDiff 100 4
done
TAG=s3061-3260 ./run.sh main 25 GraphDiff3 3061 3260
export SRC=src2 JOPTS_EXTRA="-Dharness=/w/harness20k"
S=zipf,dupes,unicode,sparse,noedges,empty,harness
for a in "main 25" "prev 25" "main 21"; do
  TAG=n20000s12 ./run.sh $a ScaleGraphDiff $S 20000 12
  TAG=star3000s12 ./run.sh $a ScaleGraphDiff star 3000 12
  TAG=n5000s13 ./run.sh $a ScaleGraphDiff zipf,dupes,unicode,sparse,noedges,empty 5000 13
  TAG=hubloops8000s15 JOPTS_EXTRA="" ./run.sh $a ScaleGraphDiff hubloops 8000 15
done
export JOPTS_EXTRA="-Dharness=/w/harness20k -Dbatch=true"
for a in "main 25" "prev 25" "main 21"; do
  TAG=batch20000s14 ./run.sh $a ScaleGraphDiff $S 20000 14
  TAG=batchstar3000s14 ./run.sh $a ScaleGraphDiff star 3000 14
done
export SRC=src2 JOPTS_EXTRA=""
for a in "main 25" "prev 25" "main 21"; do
  for s in 12 13 14; do TAG=n3000s$s ./run.sh $a LsqbScale all 3000 $s; done
  TAG=n6000s15 ./run.sh $a LsqbScale all 6000 15
  JOPTS_EXTRA="-Dbatch=true" TAG=batch3000s17 ./run.sh $a LsqbScale all 3000 17
done
echo CHAIN-WAD-GRAPH-DONE
