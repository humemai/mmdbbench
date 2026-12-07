#!/usr/bin/env bash
# Interleaved A/B (old = d0b8c6e0d0, new = fd407f1bc0) for the timing-screen candidates; analysed with ab_jsonl.py + tools/ab.py --noise. Run under taskset -c 10-11.
S=$(cd "$(dirname "$0")" && pwd); R=$S/..
for J in 25 21; do TZUTC=1 "$S/ab_run.sh" run1 cyphernestsoe $J 10 "$R/hunt-parser-20261003/final/CypherNestSoe.java"; done
TZUTC=1 "$S/ab_run.sh" run1 sqlnestguard 21 10 "$R/hunt-parser-20261003/final/SqlNestGuard.java"
XMX=3g MEM=4g TMO=1800 "$S/ab_run.sh" run1 minmaxsql 21 10 "$R/minmax-sql/MinMaxSql.java" 1000000
"$S/ab_run.sh" runner parallelscanlimitstall 21 10 env IMG=@IMG@ timeout 600 "$S/runners/parallel-scan-limit-stall/run.sh" 100000 5000 unclosed 21 6-7
# log-line count check (not timing): LimitInterruptClose b16, 3 more runs per arm
MEM=4g XMX=3g TMO=3600 JVMFLAGS=-Darcadedb.parallelScanProducerPoolThreads=16 "$S/ab_run.sh" run1 limitinterrupt-b16 25 3 "$R/limit-interrupt-close/LimitInterruptClose.java" 100 16 400000 400
"$S/cleanup_sweep.sh"
echo ABCHAIN-DONE
