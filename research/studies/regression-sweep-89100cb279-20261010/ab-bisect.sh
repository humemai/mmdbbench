#!/usr/bin/env bash
# ab-bisect.sh: where does the MinMaxSql Cypher signal (index-answered Cypher queries, p50 of calls 6-20, +6 to +14 percent) enter? A = fd407f1bc0 (the base), B = an
# intermediate main build that was already built for other work (jars in ~/build-scratch/jars-<sha10>), JDK 25, 12 rounds. Run under taskset -c 10-11.
S=$(cd "$(dirname "$0")" && pwd); R=$S/..
export GATE_C=65
# the SelfLoopStar probe (added to list-d.txt after the first pass; completed list lines are skipped): both arms, both JDKs
for J in 25 21; do for ARM in base new; do
  case $ARM in base) L=$HOME/build-scratch/ci-37842207157/arcadedb-lib;; new) L=$HOME/build-scratch/jars-89100cb279/arcadedb-lib;; esac
  RUN1=$S/wrap.sh "$S/queue.sh" "$S/list-d.txt" "$L" $ARM $J
done; done
# the same probe on the head (fd407f1bc0 against 89100cb279), both JDKs
for J in 25 21; do XMX=3g MEM=4g TMO=900 "$S/ab_run.sh" run1 expandcount $J 12 "$S/src/ExpandCount.java"; done
for b in ${BIS:-0dc7e18b58 d665a0728d}; do
  NEWLIB=$HOME/build-scratch/jars-$b/arcadedb-lib XMX=3g MEM=4g TMO=1800 "$S/ab_run.sh" run1 minmax-bis-$b 25 12 "$R/minmax-sql/MinMaxSql.java" 1000000
  NEWLIB=$HOME/build-scratch/jars-$b/arcadedb-lib XMX=3g MEM=4g TMO=900 "$S/ab_run.sh" run1 expandcount-bis-$b 25 12 "$S/src/ExpandCount.java"
done
"$S/cleanup_sweep.sh"; echo ABBISECT-DONE
