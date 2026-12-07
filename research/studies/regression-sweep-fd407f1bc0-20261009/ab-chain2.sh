#!/usr/bin/env bash
# Confirmation of the one 'B worse' figure of ab-chain.sh (MinMaxSql "Cypher count WHERE a = 777", index, JDK 21): a second JDK 21 run and a JDK 25 run.
S=$(cd "$(dirname "$0")" && pwd); R=$S/..
XMX=3g MEM=4g TMO=1800 "$S/ab_run.sh" run1 minmaxsql-rep2 21 10 "$R/minmax-sql/MinMaxSql.java" 1000000
XMX=3g MEM=4g TMO=1800 "$S/ab_run.sh" run1 minmaxsql 25 10 "$R/minmax-sql/MinMaxSql.java" 1000000
"$S/cleanup_sweep.sh"; echo ABCHAIN2-DONE
