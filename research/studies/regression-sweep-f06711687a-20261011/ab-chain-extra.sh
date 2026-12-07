#!/usr/bin/env bash
# Extra rounds for the sets that kept fewer than 7 clean pairs (gavplancache: 4 of 14, temperature / noise drops) and a lookupByRID A/B (RidLookupScaling). Run under taskset -c 10-11.
S=$(cd "$(dirname "$0")" && pwd); R=$S/..; export GATE_C=65
RUN1=$S/wrap.sh XMX=3g MEM=4g TMO=900 "$S/ab_run.sh" run1 gavplancache 25 30 "$R/gav-lifecycle-20261010/GavPlanCache.java"
RUN1=$S/wrap.sh XMX=3g MEM=4g TMO=1500 "$S/ab_run.sh" run1 gavlifecycle 25 22 "$R/gav-lifecycle-20261010/GavLifecycle.java" 50000 8
echo EXTRA-DONE
