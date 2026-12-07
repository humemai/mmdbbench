#!/usr/bin/env bash
# Bisect of the SQL per-call slowdown seen in cypherindexedcount ("sql count a = <N>") and minmaxsql: A = O (89100cb279) against B = a build between O and N (prebuilt CI jars from earlier sessions).
# 77588b8dc6 = merge of #8307, 3f2b05217d = after the #9652 fix, 11f2d4e5d1 = #9628, 2384a46e52 = merge of #9680, f06711687a = N (already in ab/). Cores 6-7, 12 rounds, JDK 25. Run under taskset -c 10-11.
S=$(cd "$(dirname "$0")" && pwd); export GATE_C=65
for c in 77588b8dc6 3f2b05217d 11f2d4e5d1 2384a46e52; do
  NEWLIB=$HOME/build-scratch/jars-$c/arcadedb-lib XMX=3g MEM=4g TMO=900 "$S/ab_run.sh" run1 bis-sql-cic-$c 25 12 "$S/src/CypherIndexedCount.java"
done
"$S/cleanup_sweep.sh"; echo BISECT-DONE
