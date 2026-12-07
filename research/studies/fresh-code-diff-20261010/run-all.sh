#!/usr/bin/env bash
# REMOVE WHEN: the fresh-code hunt of 2026-10-10 is handed back and its findings are filed or dropped.
# run-all.sh [phase...]: serial, one container at a time on cores 14-15 (run1.sh waits while ~/build-scratch/.laptop-quiet exists).
# phases: gav ts crash. arms: new = main 9478dfefdd, ref = 89100cb279. JDK 25 first, then 21.
S=$(cd "$(dirname "$0")" && pwd); W=$HOME/build-scratch/fresh-20261010; mkdir -p "$S/out" "$W/data"
declare -A LIB=( [new]=$HOME/build-scratch/jars-9478dfefdd/arcadedb-lib [ref]=$HOME/build-scratch/jars-89100cb279/arcadedb-lib )
phases=${*:-gav ts crash}
run() { # NAME SRC ARM JDK [args]
  local name=$1 src=$2 arm=$3 jdk=$4; shift 4
  XMX=${XMX:-1536m} MEM=${MEM:-2g} TMO=${TMO:-3000} "$S/run1.sh" "$S/src/$src.java" "${LIB[$arm]}" $jdk "$S/out/$name-$arm-jdk$jdk" "$@" >/dev/null 2>&1
  echo "$(date +%T) $name $arm jdk$jdk rc=$?"
}
for p in $phases; do case $p in
  gav) for jdk in 25 21; do for arm in new ref; do run gavfresh GavFresh $arm $jdk @D@ 3000; done; done ;;
  ts) for jdk in 25 21; do for arm in new ref; do run tsfresh TsFresh $arm $jdk @D@; done; done ;;
  crash)
    for arm in new ref; do
      for mode in OFF SYNCHRONOUS ASYNCHRONOUS; do for fl in regular light; do
        D=$W/data/crash-$arm-$mode-$fl; rm -rf "$D"; mkdir -p "$D"
        for cyc in 1 2; do
          DATA=$D KILLAFTER=$((15 + RANDOM % 25)) run gavcrash-w$cyc-$mode-$fl GavCrash $arm 25 @D@ write $mode $fl
          last=$(grep -c . /dev/null; grep COMMITTED "$S/out/gavcrash-w$cyc-$mode-$fl-$arm-jdk25.txt" | tail -1 | awk '{print $2}')
          DATA=$D run gavcrash-v$cyc-$mode-$fl GavCrash $arm 25 @D@ verify $mode $fl "${last:--1}"
        done
        rm -rf "$D"
      done; done
      D=$W/data/tscrash-$arm; rm -rf "$D"; mkdir -p "$D"
      for cyc in 1 2 3; do
        DATA=$D KILLAFTER=$((12 + RANDOM % 20)) run tscrash-w$cyc TsCrash $arm 25 @D@ write
        last=$(grep COMMITTED "$S/out/tscrash-w$cyc-$arm-jdk25.txt" | tail -1 | awk '{print $2}')
        DATA=$D run tscrash-v$cyc TsCrash $arm 25 @D@ verify "${last:--1}"
      done
      rm -rf "$D"
    done ;;
esac; done
echo ALL-DONE
