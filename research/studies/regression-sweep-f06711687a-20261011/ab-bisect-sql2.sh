#!/usr/bin/env bash
# Second bisect step: A = O (89100cb279) against 2b0a7a636f (the parent of the first #8307 commit) and dcc1e83f42 (the first #8307 commit); CypherIndexedCount (steady state) and ColdIndexedCypher (fresh JVM per sample). Cores 6-7, JDK 25. Run under taskset -c 10-11.
S=$(cd "$(dirname "$0")" && pwd); export GATE_C=65
for c in 2b0a7a636f dcc1e83f42; do
  NEWLIB=$HOME/build-scratch/jars-$c/arcadedb-lib XMX=3g MEM=4g TMO=900 "$S/ab_run.sh" run1 bis-sql-cic-$c 25 12 "$S/src/CypherIndexedCount.java"
  NEWLIB=$HOME/build-scratch/jars-$c/arcadedb-lib XMX=2g MEM=3g TMO=600 "$S/ab_run.sh" run1 bis-cold-$c 25 20 "$S/src/ColdIndexedCypher.java"
done
# the cold path on the builds already at hand
for c in 77588b8dc6 3f2b05217d 2384a46e52; do
  NEWLIB=$HOME/build-scratch/jars-$c/arcadedb-lib XMX=2g MEM=3g TMO=600 "$S/ab_run.sh" run1 bis-cold-$c 25 20 "$S/src/ColdIndexedCypher.java"
done
"$S/cleanup_sweep.sh"; echo BISECT2-DONE
