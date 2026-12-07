#!/usr/bin/env bash
# REMOVE WHEN: the thin A/B sets of the 6d7e4400a3 sweep (too few clean pairs on 2026-10-19) have verdicts. Resumes ab_run.sh to 40 rounds (the first 22 were taken on a busy day, 2026-10-19)
# for each (A = a77e4fef37, B = 6d7e4400a3, cores 6-7, helpers 10-11), in a quiet window; then ab_analyse.
S=$(cd "$(dirname "$0")" && pwd); R=$S/..; export GATE_C=65 GATE_WAIT=7200 GATE_MIN=720
X=2g; M=3g
( unset RUN1
  XMX=$X MEM=$M TMO=900 "$S/ab_run.sh" run1 cypherindexedcount 25 40 "$S/src/CypherIndexedCount.java"
  XMX=$X MEM=$M TMO=1800 "$S/ab_run.sh" run1 minmaxsql 25 40 "$R/minmax-sql/MinMaxSql.java" 1000000
  XMX=$X MEM=$M TMO=900 "$S/ab_run.sh" run1 traversecost 25 40 "$R/traverse-cost/TraverseCost.java" 200000 5 100 )
# gavlifecycle has its verdicts (2026-10-20 05:46)
"$S/ab_analyse.sh" cypherindexedcount-jdk25 minmaxsql-jdk25 traversecost-jdk25
"$S/cleanup_sweep.sh" >/dev/null; echo AB-THIN-DONE
