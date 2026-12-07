#!/usr/bin/env bash
# Interleaved A/B (old = fd407f1bc0, new = 89100cb279; ab.py with --noise) for the 2026-10-10 additions and the MinMaxSql watch item. Run under taskset -c 10-11.
# N = 12 kept rounds after the warm-up round 0 (the task asked for at least 11). GATE_C=65 is applied by ab_run.sh before every JVM.
S=$(cd "$(dirname "$0")" && pwd); R=$S/..
export RUN1=$S/wrap.sh GATE_C=65
N=${N:-12}
# watch item: MinMaxSql (as the 2026-10-09 sweep) and the steady-state minimal repro, both JDKs (RUN1 reset: plain run1.sh, no canon)
( unset RUN1
  for J in 21 25; do
    XMX=3g MEM=4g TMO=1800 "$S/ab_run.sh" run1 minmaxsql $J 12 "$R/minmax-sql/MinMaxSql.java" 1000000
    XMX=3g MEM=4g TMO=900 "$S/ab_run.sh" run1 cypherindexedcount $J 16 "$S/src/CypherIndexedCount.java"
  done )
for J in 25 21; do
  XMX=3g MEM=4g TMO=900 "$S/ab_run.sh" run1 lsqbq4q7 $J $N "$R/rehearsal-2611-20261009/lsqb-q4q7/LsqbQ4Q7.java" 30000 20
done
XMX=3g MEM=4g TMO=1800 "$S/ab_run.sh" run1 gavlsqbshape 25 $N "$R/gav-lsqb-shape-20261009/GavLsqbShape.java"
XMX=3g MEM=4g TMO=900 "$S/ab_run.sh" run1 gavplancache 25 $N "$R/gav-lifecycle-20261010/GavPlanCache.java"
XMX=3g MEM=4g TMO=900 "$S/ab_run.sh" run1 gavasyncreopen 25 $N "$R/gav-lifecycle-20261010/GavAsyncReopen.java"
XMX=3g MEM=4g TMO=1500 "$S/ab_run.sh" run1 gavlifecycle 25 $N "$R/gav-lifecycle-20261010/GavLifecycle.java" 50000 8
XMX=2g MEM=4g TMO=1800 DATADIR=$HOME/bench-data "$S/ab_run.sh" run1 vecreopen-euclidean-none 25 $N "$R/vector-lifecycle-20261010/VectorReopenCost.java" EUCLIDEAN NONE
# first-pass screen candidates (timing-screen.txt, slower side): plain run1.sh / runners
( unset RUN1
  for J in 25 21; do
    TZUTC=1 "$S/ab_run.sh" run1 cyphernestsoe $J 12 "$R/hunt-parser-20261003/final/CypherNestSoe.java"
    TZUTC=1 "$S/ab_run.sh" run1 sqlnestguard $J 12 "$R/hunt-parser-20261003/final/SqlNestGuard.java"
  done
  "$S/ab_run.sh" runner prefixandmin 25 12 "$S/runners/planner-probe/run-prefix.sh" @IMG@ 25 6-7
  "$S/ab_run.sh" runner parallelscanlimitstall 21 12 env IMG=@IMG@ timeout 600 "$S/runners/parallel-scan-limit-stall/run.sh" 100000 5000 unclosed 21 6-7 )
"$S/cleanup_sweep.sh"; echo ABCHAIN-D-DONE
