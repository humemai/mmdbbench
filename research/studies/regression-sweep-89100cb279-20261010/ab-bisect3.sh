#!/usr/bin/env bash
# ab-bisect3.sh: inside the #9601 branch. A = d665a0728d (the branch's parent, no signal), B = fe9fbc3f63 (the branch's first commit) and B = b892bc0da2 (its head).
# MinMaxSql (cold p50 of calls 6-20) and the steady-state CypherIndexedCount, JDK 25, 20 rounds each for the first pair, 12 for the second.
S=$(cd "$(dirname "$0")" && pwd); R=$S/..
export GATE_C=65
export OLDLIB=$HOME/build-scratch/jars-d665a0728d/arcadedb-lib
NEWLIB=$HOME/build-scratch/jars-fe9fbc3f63/arcadedb-lib XMX=3g MEM=4g TMO=1800 "$S/ab_run.sh" run1 minmax-bis-fe9fbc3f63 25 20 "$R/minmax-sql/MinMaxSql.java" 1000000
NEWLIB=$HOME/build-scratch/jars-fe9fbc3f63/arcadedb-lib XMX=3g MEM=4g TMO=900 "$S/ab_run.sh" run1 cic-bis-fe9fbc3f63 25 20 "$S/src/CypherIndexedCount.java"
NEWLIB=$HOME/build-scratch/jars-b892bc0da2/arcadedb-lib XMX=3g MEM=4g TMO=1800 "$S/ab_run.sh" run1 minmax-bis-b892bc0da2 25 12 "$R/minmax-sql/MinMaxSql.java" 1000000
"$S/cleanup_sweep.sh"; echo ABBISECT3-DONE
