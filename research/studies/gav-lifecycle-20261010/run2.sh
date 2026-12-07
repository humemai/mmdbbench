#!/usr/bin/env bash
S=$(cd "$(dirname "$0")" && pwd); R1=$S/../regression-sweep-fd407f1bc0-20261009/run1.sh
for arm in r26101:$HOME/build-scratch/lib-official-26.10.1 new:$HOME/build-scratch/jars-a7d931233d/arcadedb-lib; do
  XMX=3g MEM=4g TMO=900 "$R1" "$S/GavAsyncReopen.java" "${arm#*:}" 25 "$S/out/asyncreopen2-${arm%%:*}"
done
grep -H "RESULT\|engine\|Exception" "$S"/out/asyncreopen2-*.txt | sed "s|$S/out/||" | cut -c1-900
