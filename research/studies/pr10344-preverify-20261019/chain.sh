#!/bin/bash
# REMOVE WHEN: PR ArcadeData/arcadedb#10344 is merged or closed and its pre-verify comment is posted.
cd "$(dirname "$0")"
for N in 1000000 2000000; do for i in 1 2 3 4 5; do ./time.sh 6d7e4400a3 $N main; ./time.sh d3f48e8f79 $N head; done; done
./time.sh d3f48e8f79 1000000 head-min0 -Darcadedb.index.buildSortedUniqueMinRecords=0
echo done > out/chain.done
