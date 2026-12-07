#!/usr/bin/env bash
# REMOVE WHEN: the gap-triage-20261013 findings are filed or closed.
# cold_loop.sh JDK N: N fresh JVMs per first-language on a copy of the kept Cold database (cores 10-11, nice 19, 1 GiB container)
JDK=$1; N=$2; cd "$(dirname "$0")"
for i in $(seq 1 $N); do for first in cypher sql; do
  DBSRC=$HOME/build-scratch/gap-triage-20261013/db-keep-Cold MEM=1g XMX=768m ./run.sh 10-11 19 $JDK out/cold-$JDK-$first-$i Cold -- @DB@ run $first
  grep '^first=' out/cold-$JDK-$first-$i.txt
done; done
