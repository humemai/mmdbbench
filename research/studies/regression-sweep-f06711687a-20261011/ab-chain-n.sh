#!/usr/bin/env bash
# Interleaved A/B (A = old = O = 89100cb279, B = new = N = f06711687a; tools/ab.py with --noise, round 0 dropped), timing runs on cores 6-7 (ab_run.sh sets CORES=6-7 NICE=0), helpers
# (this script, docker clients) on cores 10-11. The set: the #9652 watch items (the fix is in N), view-backed LSQB shapes, GAV lifecycle times, time series aggregates, SQL / Cypher
# insert and query micro cases. N = ${N:-14} kept rounds after warm-up round 0 (>= 7 clean pairs are needed). Run under taskset -c 10-11.
S=$(cd "$(dirname "$0")" && pwd); R=$S/..
export GATE_C=65
N=${N:-14}
# 1. watch items of the previous sweep: Cypher indexed count (#9652, fixed in N), the cold path, MinMaxSql
( unset RUN1
  for J in 25 21; do
    XMX=3g MEM=4g TMO=900 "$S/ab_run.sh" run1 cypherindexedcount $J $N "$S/src/CypherIndexedCount.java"
    XMX=3g MEM=4g TMO=1800 "$S/ab_run.sh" run1 minmaxsql $J $N "$R/minmax-sql/MinMaxSql.java" 1000000
  done
  XMX=2g MEM=3g TMO=600 "$S/ab_run.sh" run1 coldcypher 25 24 "$S/src/ColdIndexedCypher.java"
  XMX=3g MEM=4g TMO=900 "$S/ab_run.sh" run1 expandcount 25 $N "$S/src/ExpandCount.java" )
# 2. view-backed LSQB shapes and GAV lifecycle (output through canon.py as in the previous A/B)
export RUN1=$S/wrap.sh
for J in 25 21; do XMX=3g MEM=4g TMO=900 "$S/ab_run.sh" run1 lsqbq4q7 $J $N "$R/rehearsal-2611-20261009/lsqb-q4q7/LsqbQ4Q7.java" 30000 20; done
XMX=3g MEM=4g TMO=1800 "$S/ab_run.sh" run1 gavlsqbshape 25 $N "$R/gav-lsqb-shape-20261009/GavLsqbShape.java"
XMX=3g MEM=4g TMO=900 "$S/ab_run.sh" run1 gavplancache 25 $N "$R/gav-lifecycle-20261010/GavPlanCache.java"
XMX=3g MEM=4g TMO=900 "$S/ab_run.sh" run1 gavasyncreopen 25 $N "$R/gav-lifecycle-20261010/GavAsyncReopen.java"
XMX=3g MEM=4g TMO=1500 "$S/ab_run.sh" run1 gavlifecycle 25 $N "$R/gav-lifecycle-20261010/GavLifecycle.java" 50000 8
# 3. time series aggregates, SQL / Cypher micro cases
( unset RUN1
  NODB=1 XMX=3g MEM=4g TMO=1800 "$S/ab_run.sh" run1 tslastpoint 25 $N "$R/TsLastPointVsDocument.java"
  XMX=3g MEM=4g TMO=1500 "$S/ab_run.sh" run1 tsfieldpredicate 25 $N "$R/ts-field-predicate-20261010/TsFieldPredicate.java" 300 7
  NODB=1 JVMFLAGS="-Drepro.dir=/w/disk -Drepro.n=20000" AB_COLS=1 "$S/ab_run.sh" run1 cypherpointlookupparams 25 $N "$R/CypherPointLookupParams.java"
  XMX=3g MEM=4g TMO=1800 "$S/ab_run.sh" run1 cypherwrites-createset 25 $N "$R/cypher-writes/CypherWrites.java" 200000 1000 cypher-create-set,cypher-create-set
  XMX=3g MEM=4g TMO=1800 "$S/ab_run.sh" run1 cypherwrites-mergeprops 25 $N "$R/cypher-writes/CypherWrites.java" 200000 1000 cypher-merge-props,cypher-merge-props
  "$S/ab_run.sh" run1 traversecost 25 $N "$R/traverse-cost/TraverseCost.java" 200000 5 100
  for J in 25 21; do
    TZUTC=1 "$S/ab_run.sh" run1 cyphernestsoe $J 12 "$R/hunt-parser-20261003/final/CypherNestSoe.java"
    TZUTC=1 "$S/ab_run.sh" run1 sqlnestguard $J 12 "$R/hunt-parser-20261003/final/SqlNestGuard.java"
  done
  "$S/ab_run.sh" runner literalchurn 25 12 "$S/runners/literal-params/run.sh" @IMG@ 25 6-7
  "$S/ab_run.sh" runner prefixandmin 25 12 "$S/runners/planner-probe/run-prefix.sh" @IMG@ 25 6-7 )
"$S/cleanup_sweep.sh"; echo ABCHAIN-N-DONE
