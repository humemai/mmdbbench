#!/usr/bin/env bash
# REMOVE WHEN: the gremlin-diff candidates are filed or dropped.
# chain.sh : extra seeds on upstream main/JDK25, then seed 4 on JDK21 and on 26.10.2 (both JDKs). Run: nohup ./chain.sh > /tmp/gd-chain.log 2>&1 &
cd "$(dirname "$0")"
for s in 4 5 6 7 8; do ./rerun.sh jars-a759246daa 25 main25-s$s 5000 $s > /dev/null 2>&1; done
./rerun.sh jars-a759246daa 21 main21-s4 5000 4 > /dev/null 2>&1
./rerun.sh jars-e5040d0339 25 v26102-25-s4 5000 4 > /dev/null 2>&1
./rerun.sh jars-e5040d0339 21 v26102-21-s4 5000 4 > /dev/null 2>&1
echo CHAIN-DONE
