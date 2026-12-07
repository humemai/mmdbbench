#!/usr/bin/env bash
# REMOVE WHEN: the fresh-code hunt of 2026-10-10 is handed back and its findings are filed or dropped.
# crash-ts-more.sh ARM(9478dfefdd|89100cb279) CYCLES: repeated kill -9 of the TsCrash writer, verify after each (one container at a time, cores 14-15).
S=$(cd "$(dirname "$0")" && pwd); W=$HOME/build-scratch/fresh-20261010; arm=$1; L=$HOME/build-scratch/jars-$arm/arcadedb-lib
run() { local name=$1; shift; XMX=1536m MEM=2g TMO=600 "$S/run1.sh" "$S/src/TsCrash.java" $L 25 "$S/out/$name" "$@" >/dev/null 2>&1; echo "$(date +%T) $name rc=$?"; }
D=$W/data/tscrash-more-$arm; rm -rf "$D"; mkdir -p "$D"
for cyc in $(seq 1 $2); do
  DATA=$D KILLAFTER=$((8 + RANDOM % 12)) run tscrash2-$arm-w$cyc @D@ write
  last=$(grep COMMITTED "$S/out/tscrash2-$arm-w$cyc.txt" | tail -1 | awk '{print $2}')
  DATA=$D run tscrash2-$arm-v$cyc @D@ verify "${last:--1}"
done
rm -rf "$D"; echo TSCRASH-DONE
