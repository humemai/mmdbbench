#!/usr/bin/env bash
# REMOVE WHEN: the GAV "after READY again" slowdown (sweep 6d7e4400a3 vs a77e4fef37, 2026-10-20) is bisected, filed and verified.
# bisect-plancache.sh OLDSHA NEWSHA...: GavPlanCache interleaved A/B (A = OLDSHA jars, B = each NEWSHA), 10 rounds, cores 6-7, helpers on 10-11, as the sweep's chain did; then ab_analyse.
S=$(cd "$(dirname "$0")" && pwd); R=$S/..; export GATE_C=65 GATE_WAIT=7200 GATE_MIN=720; H=$HOME/build-scratch
A=$1; shift
for B in "$@"; do
  N=plancache-$A-$B
  OLDLIB=$H/jars-$A/arcadedb-lib NEWLIB=$H/jars-$B/arcadedb-lib XMX=2g MEM=3g TMO=900 RUN1=$S/wrap.sh "$S/ab_run.sh" run1 "$N" 25 ${ROUNDS:-10} "$R/gav-lifecycle-20261010/GavPlanCache.java"
  "$S/ab_analyse.sh" "$N-jdk25" | tail -1
  echo "$B: $(grep -A3 "after READY again.*#0', 2" "$S/ab/$N-jdk25/ab-verdicts.log" | grep -E 'median ratio|VERDICT' | tr '\n' ' ')"
done
echo BISECT-DONE
