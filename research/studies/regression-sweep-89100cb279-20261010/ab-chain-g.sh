#!/usr/bin/env bash
# Watch item from the 2026-10-09 sweep ("MinMaxSql indexed Cypher count 4-17% slower, suspect #9502"), re-checked on the SAME pair it was found on:
# A = d0b8c6e0d0 (the jars of that sweep), B = fd407f1bc0. MinMaxSql, the cold minimal repro and the steady-state repro, JDK 25. Run under taskset -c 10-11.
S=$(cd "$(dirname "$0")" && pwd); R=$S/..
export GATE_C=65 OLDLIB=$HOME/build-scratch/sweep-d0b8c6e0d0/lib NEWLIB=$HOME/build-scratch/ci-37842207157/arcadedb-lib
trap 'rm -f "$HOME/build-scratch/.laptop-quiet"' EXIT
touch "$HOME/build-scratch/.laptop-quiet"
XMX=3g MEM=4g TMO=1800 "$S/ab_run.sh" run1 minmax-prev-d0b8-vs-fd40 25 16 "$R/minmax-sql/MinMaxSql.java" 1000000
XMX=2g MEM=3g TMO=600 "$S/ab_run.sh" run1 coldcypher-prev-d0b8-vs-fd40 25 24 "$S/src/ColdIndexedCypher.java"
XMX=3g MEM=4g TMO=900 "$S/ab_run.sh" run1 cic-prev-d0b8-vs-fd40 25 16 "$S/src/CypherIndexedCount.java"
"$S/cleanup_sweep.sh"; echo ABCHAIN-G-DONE
