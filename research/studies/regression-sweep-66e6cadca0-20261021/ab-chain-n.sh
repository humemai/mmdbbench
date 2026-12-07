#!/usr/bin/env bash
# Interleaved A/B (A = old = O = 6d7e4400a3, B = new = N = 66e6cadca0; tools/ab.py with --noise, round 0 dropped), timing runs on cores 6-7 (ab_run.sh sets CORES=6-7 NICE=0), helpers
# (this script, docker clients) on cores 10-11. The set: SQL count of a repeated text (CypherIndexedCount), MinMaxSql, TraverseCost, the time series last point, GAV lifecycle, the LSQB shapes,
# then the figures the new commits speed up. ADAPTIVE: each figure set is run for N0 = ${N0:-10} kept rounds, then two more rounds at a time until the figure with the fewest clean pairs has >= 10
# (ab.py drops rounds the noise log marks and pairs whose arms differ in temperature or throttling) or the set reaches ${NMAX:-22} rounds. A second pass against 89100cb279 (suffix -v8910,
# OLDLIB / OLDIMG overridden) for the figures where the previous sweep found N slower than 89100cb279. Resumable: a run whose output exists is not repeated.
# Order = priority (the run is long: every run waits for the package temperature to fall to 65 C, up to 300 s, for cores 6-7 to be free of other sessions' containers, and for the memory gate). Run under taskset -c 10-11.
S=$(cd "$(dirname "$0")" && pwd); R=$S/..
export GATE_C=65 GATE_WAIT=7200 GATE_MIN=720
N0=${N0:-10}; NMAX=${NMAX:-22}; WANT=${WANT:-10}
H=$HOME/build-scratch
set_ref() { export OLDLIB=$H/jars-89100cb279/arcadedb-lib OLDIMG=arcadedb-snap:sweep-89100cb279-ci; }
# heap and cap of the A/B runs: the previous sweep used 3g in 4g; the laptop sits at 9 to 12 GB MemAvailable, so the default here is 2g in 3g (gate: MemAvailable minus cap >= 8 GiB). Both arms always get the same.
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
# 1. the four quick required figures, JDK 25 (done in the first passes of this chain), and the second reference for the first two
( unset RUN1
  TMO=900 ab run1 cypherindexedcount 25 "$S/src/CypherIndexedCount.java"
  TMO=1800 ab run1 minmaxsql 25 "$R/minmax-sql/MinMaxSql.java" 1000000
  TMO=900 ab run1 traversecost 25 "$R/traverse-cost/TraverseCost.java" 200000 5 100
  NODB=1 TMO=1800 ab run1 tslastpoint 25 "$R/TsLastPointVsDocument.java"
  set_ref
  TMO=900 ab run1 cypherindexedcount-v8910 25 "$S/src/CypherIndexedCount.java"
  TMO=1800 ab run1 minmaxsql-v8910 25 "$R/minmax-sql/MinMaxSql.java" 1000000 )
# 2. the slow GAV and LSQB figures (output through canon.py), at most 16 rounds each
export RUN1=$S/wrap.sh
# cores 6-7 were held by another session for most of the day: these three run 7 rounds first (ab.py needs 7 clean pairs for a verdict), more only if time allows
N0=7 WANT=7 NMAX=12 TMO=1500 ab run1 gavlifecycle 25 "$R/gav-lifecycle-20261010/GavLifecycle.java" 50000 8
N0=7 WANT=7 NMAX=12 TMO=1800 ab run1 gavlsqbshape 25 "$R/gav-lsqb-shape-20261009/GavLsqbShape.java"
N0=7 WANT=7 NMAX=12 TMO=900 ab run1 lsqbq4q7 25 "$R/rehearsal-2611-20261009/lsqb-q4q7/LsqbQ4Q7.java" 30000 20
# 3. the rest of the second reference, JDK 21 and the remaining figures
( unset RUN1; set_ref
  TMO=900 ab run1 traversecost-v8910 25 "$R/traverse-cost/TraverseCost.java" 200000 5 100
  NODB=1 TMO=1800 ab run1 tslastpoint-v8910 25 "$R/TsLastPointVsDocument.java" )
( unset RUN1
  TMO=900 ab run1 cypherindexedcount 21 "$S/src/CypherIndexedCount.java"
  TMO=1800 ab run1 minmaxsql 21 "$R/minmax-sql/MinMaxSql.java" 1000000
  TMO=1500 ab run1 tsfieldpredicate 25 "$R/ts-field-predicate-20261010/TsFieldPredicate.java" 300 7
  NODB=1 JVMFLAGS="-Drepro.dir=/w/disk -Drepro.n=20000" AB_COLS=1 ab run1 cypherpointlookupparams 25 "$R/CypherPointLookupParams.java" )
TMO=900 NMAX=16 ab run1 lsqbq4q7 21 "$R/rehearsal-2611-20261009/lsqb-q4q7/LsqbQ4Q7.java" 30000 20
TMO=900 NMAX=16 ab run1 gavplancache 25 "$R/gav-lifecycle-20261010/GavPlanCache.java"
( set_ref
  NMAX=16 TMO=1500 ab run1 gavlifecycle-v8910 25 "$R/gav-lifecycle-20261010/GavLifecycle.java" 50000 8 )
"$S/cleanup_sweep.sh"; echo ABCHAIN-N-DONE
