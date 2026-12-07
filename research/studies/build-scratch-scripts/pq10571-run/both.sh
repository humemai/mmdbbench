#!/usr/bin/env bash
R=$BUILD_SCRATCH/pq10571-run
$R/run1.sh s1 -pl engine,ha-raft -am test -DskipITs -Dtest='Issue10568ProductReopenOrdinalMapTest,Issue9796*,Issue9917*,LSMVectorIndexOrdinalMapFileTest,Issue9751*,Issue9638*'
$R/run1.sh s2 -pl engine -am test -DskipITs -Dgroups=vector
