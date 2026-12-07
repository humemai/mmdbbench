#!/usr/bin/env bash
# Extra rounds for the sets that kept fewer than 7 clean pairs (temperature/throttle mismatch, noisy samples dropped by ab.py --noise). ab_run.sh skips the rounds that exist and adds the missing ones.
S=$(cd "$(dirname "$0")" && pwd); R=$S/..
export GATE_C=65
( unset RUN1
  XMX=3g MEM=4g TMO=900 "$S/ab_run.sh" run1 expandcount 25 20 "$S/src/ExpandCount.java"
  "$S/ab_run.sh" runner prefixandmin 25 24 "$S/runners/planner-probe/run-prefix.sh" @IMG@ 25 6-7 )
export RUN1=$S/wrap.sh
XMX=3g MEM=4g TMO=900 "$S/ab_run.sh" run1 gavplancache 25 20 "$R/gav-lifecycle-20261010/GavPlanCache.java"
XMX=3g MEM=4g TMO=1500 "$S/ab_run.sh" run1 gavlifecycle 25 16 "$R/gav-lifecycle-20261010/GavLifecycle.java" 50000 8
"$S/cleanup_sweep.sh"; echo ABCHAIN-E-DONE
