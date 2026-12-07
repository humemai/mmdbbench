#!/usr/bin/env bash
# run.sh: GavLsqbShape on 26.10.1, pre-#9534 main fd407f1bc0, and the #9534 merge 31930bb8bb, JDK 25, through the sweep's run1.sh
# (cores 6-7, one container at a time, memory gate). Expect served=yes on 26.10.1 and 31930bb8bb, served=NO on fd407f1bc0.
set -u
S=$(cd "$(dirname "$0")" && pwd); R1=$S/../regression-sweep-fd407f1bc0-20261009/run1.sh
mkdir -p "$S/out"
for arm in r26101:$HOME/build-scratch/lib-official-26.10.1 fd407f1bc0:$HOME/build-scratch/ci-37842207157/arcadedb-lib \
           31930bb8bb:$HOME/build-scratch/jars-31930bb8bb/arcadedb-lib; do
  XMX=3g MEM=4g TMO=1800 "$R1" "$S/GavLsqbShape.java" "${arm#*:}" 25 "$S/out/${arm%%:*}"
done
grep -H RESULT "$S"/out/*.txt; grep -H TIME "$S"/out/*.raw
