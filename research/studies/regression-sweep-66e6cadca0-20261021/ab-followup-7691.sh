#!/usr/bin/env bash
# REMOVE WHEN: the 66e6cadca0 sweep's timing candidates are triaged. Re-measures the four sets this sweep flagged (gavlsqbshape,
# gavplancache, lsqbq4q7 JDK 21, tsfieldpredicate) with more rounds, A = 6d7e4400a3 (this sweep's O) against B = 7691ae7571 (main
# with #10496's view changes), via this folder's ab()/ab_run.sh (OLDLIB/NEWLIB overridden). Waits for ab-10496-merge.sh to end.
S=$(cd "$(dirname "$0")" && pwd); R=$S/..
export GATE_C=65 GATE_WAIT=7200 GATE_MIN=720
N0=${N0:-10}; NMAX=${NMAX:-22}; WANT=${WANT:-10}
H=$HOME/build-scratch
set_ref() { export OLDLIB=$H/jars-89100cb279/arcadedb-lib OLDIMG=arcadedb-snap:sweep-89100cb279-ci; }
X=${ABX:-2g}; M=${ABM:-3g}
clean() { # clean NAME-jdkJ : the smallest "clean pairs" over the figures of the set (a figure ab.py calls "too few" counts as 0)
  "$S/ab_analyse.sh" "$1" > /dev/null 2>&1
  grep -h -o 'clean pairs [0-9][0-9]*' "$S/ab/$1/ab-verdicts.log" | awk '{print $3}' | sort -n | head -1
}
ab() { # ab MODE NAME JDK CMD... : N0 rounds, then +2 until clean pairs >= WANT or NMAX
  local mode=$1 name=$2 jdk=$3 n=$N0; shift 3
  while :; do
    XMX=$X MEM=$M "$S/ab_run.sh" "$mode" "$name" "$jdk" "$n" "$@"
    local c; c=$(clean "$name-jdk$jdk"); echo "$(date +%T) $name jdk$jdk rounds $n clean pairs ${c:-0}"
    [ "${c:-0}" -ge "$WANT" ] || [ "$n" -ge "$NMAX" ] && break
    n=$((n + 2))
  done
}
until grep -q AB-10496-MERGE-DONE "$R/ab-10496-merge.log" 2>/dev/null; do sleep 120; done
export OLDLIB=$H/jars-6d7e4400a3/arcadedb-lib NEWLIB=$H/jars-7691ae7571/arcadedb-lib
N0=12 WANT=12 NMAX=20 TMO=1800 ab run1 gavlsqbshape-fu7691 25 "$R/gav-lsqb-shape-20261009/GavLsqbShape.java"
N0=12 WANT=12 NMAX=20 TMO=900 ab run1 gavplancache-fu7691 25 "$R/gav-lifecycle-20261010/GavPlanCache.java"
N0=12 WANT=12 NMAX=20 TMO=900 ab run1 lsqbq4q7-fu7691 21 "$R/rehearsal-2611-20261009/lsqb-q4q7/LsqbQ4Q7.java" 30000 20
N0=12 WANT=12 NMAX=20 TMO=1500 ab run1 tsfieldpredicate-fu7691 25 "$R/ts-field-predicate-20261010/TsFieldPredicate.java" 300 7
for n in gavlsqbshape-fu7691-jdk25 gavplancache-fu7691-jdk25 lsqbq4q7-fu7691-jdk21 tsfieldpredicate-fu7691-jdk25; do "$S/ab_analyse.sh" "$n" > /dev/null 2>&1; echo "== $n"; grep -h "VERDICT\|clean pairs" "$S/ab/$n/ab-verdicts.log" | sort | uniq -c | head -8; done
echo FU-DONE
