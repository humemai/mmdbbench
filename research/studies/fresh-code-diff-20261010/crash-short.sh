#!/usr/bin/env bash
# REMOVE WHEN: the fresh-code hunt of 2026-10-10 is handed back and its findings are filed or dropped.
# crash-short.sh: kill -9 (docker kill -s KILL) of a loading JVM, then reopen and verify; main 9478dfefdd, JDK 25, one container at a time on cores 14-15.
S=$(cd "$(dirname "$0")" && pwd); W=$HOME/build-scratch/fresh-20261010; L=$HOME/build-scratch/jars-9478dfefdd/arcadedb-lib
run() { local name=$1 src=$2; shift 2; XMX=1536m MEM=2g TMO=600 "$S/run1.sh" "$S/src/$src.java" $L 25 "$S/out/$name" "$@" >/dev/null 2>&1; echo "$(date +%T) $name rc=$?"; }
D=$W/data/tscrash; rm -rf "$D"; mkdir -p "$D"
for cyc in 1 2; do
  DATA=$D KILLAFTER=$((15 + RANDOM % 15)) run tscrash-w$cyc-new TsCrash @D@ write
  last=$(grep COMMITTED "$S/out/tscrash-w$cyc-new.txt" | tail -1 | awk '{print $2}')
  DATA=$D run tscrash-v$cyc-new TsCrash @D@ verify "${last:--1}"
done
rm -rf "$D"
for combo in OFF:regular SYNCHRONOUS:light ASYNCHRONOUS:regular SYNCHRONOUS:regular; do
  mode=${combo%%:*}; fl=${combo##*:}; D=$W/data/gavcrash-$mode-$fl; rm -rf "$D"; mkdir -p "$D"
  DATA=$D KILLAFTER=$((15 + RANDOM % 15)) run gavcrash-w-$mode-$fl GavCrash @D@ write $mode $fl
  last=$(grep COMMITTED "$S/out/gavcrash-w-$mode-$fl.txt" | tail -1 | awk '{print $2}')
  DATA=$D run gavcrash-v-$mode-$fl GavCrash @D@ verify $mode $fl "${last:--1}"
  rm -rf "$D"
done
echo CRASH-DONE
