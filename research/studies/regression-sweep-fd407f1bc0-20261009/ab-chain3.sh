#!/usr/bin/env bash
# Minimal repro A/B (src/CypherIndexedCount.java, steady state, many calls) for the MinMaxSql "Cypher count WHERE a = 777" signal, both JDKs. (first run N=8, extended to N=16 because temperature and one noisy sample left fewer than 7 clean pairs)
S=$(cd "$(dirname "$0")" && pwd)
for J in 21 25; do XMX=3g MEM=4g TMO=900 "$S/ab_run.sh" run1 cypherindexedcount $J 16 "$S/src/CypherIndexedCount.java"; done
"$S/cleanup_sweep.sh"; echo ABCHAIN3-DONE
