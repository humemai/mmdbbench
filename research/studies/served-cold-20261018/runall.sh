#!/bin/sh
# runs all fresh-start experiments sequentially (5 starts per cell)
S=/tmp/claude-1000/-home-tk-repos-humemai/444f03a5-2936-4d8a-af44-33d62a815481/scratchpad
D=$(dirname $0)
REL=arcadedata/arcadedb:26.10.2; SNAP=arcadedb-snap:sweep-a759246daa-ci
for i in 1 2 3 4 5; do
 for mode in q s; do
  python3 $D/driver.py run $REL rel-$mode $mode $S/data-rel $S/runs 1 ""
  python3 $D/driver.py run $SNAP snap-$mode $mode $S/data-snap $S/runs 1 ""
 done
 python3 $D/driver.py run $REL rel-q-nopoly q $S/data-rel $S/runs 1 "-Darcadedb.polyglotEngineEnabled=false"
 python3 $D/driver.py run $SNAP snap-q-nopoly q $S/data-snap $S/runs 1 "-Darcadedb.polyglotEngineEnabled=false"
 python3 $D/driver.py run $REL rel-pg pg $S/data-rel $S/runs 1 ""
 python3 $D/driver.py run $SNAP snap-pg pg $S/data-snap $S/runs 1 ""
done
for i in 1 2 3; do
 python3 $D/driver.py run $SNAP snap-jfr q $S/data-snap $S/runs-jfr 1 "" --jfr
done
echo ALLDONE
