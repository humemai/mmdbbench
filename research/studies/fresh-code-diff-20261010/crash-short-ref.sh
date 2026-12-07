#!/usr/bin/env bash
# REMOVE WHEN: the fresh-code hunt of 2026-10-10 is handed back and its findings are filed or dropped.
# crash-short.sh: kill -9 (docker kill -s KILL) of a loading JVM, then reopen and verify; reference 89100cb279 (before #9572/#9688), JDK 25, one container at a time on cores 14-15.
S=$(cd "$(dirname "$0")" && pwd); W=$HOME/build-scratch/fresh-20261010; L=$HOME/build-scratch/jars-89100cb279/arcadedb-lib
run() { local name=$1 src=$2; shift 2; XMX=1536m MEM=2g TMO=600 "$S/run1.sh" "$S/src/$src.java" $L 25 "$S/out/$name" "$@" >/dev/null 2>&1; echo "$(date +%T) $name rc=$?"; }
for combo in SYNCHRONOUS:regular OFF:regular; do
  mode=${combo%%:*}; fl=${combo##*:}; D=$W/data/gavcrash-$mode-$fl; rm -rf "$D"; mkdir -p "$D"
  DATA=$D KILLAFTER=$((15 + RANDOM % 15)) run gavcrash-ref-w-$mode-$fl GavCrash @D@ write $mode $fl
  last=$(grep COMMITTED "$S/out/gavcrash-ref-w-$mode-$fl.txt" | tail -1 | awk '{print $2}')
  DATA=$D run gavcrash-ref-v-$mode-$fl GavCrash @D@ verify $mode $fl "${last:--1}"
  rm -rf "$D"
done
echo CRASH-DONE
