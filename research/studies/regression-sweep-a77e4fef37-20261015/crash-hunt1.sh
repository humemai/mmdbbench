#!/usr/bin/env bash
# crash-hunt1.sh [ARMS]: crash-hunt.sh with ONE write/kill/verify cycle per GavCrash configuration (cycle 2 hit OutOfMemoryError in verify on both builds in the previous sweep). Original header: crash-hunt.sh [ARMS]: the kill -9 harnesses of the 2026-10-10 fresh-code hunt (GavCrash write+verify for 3 update modes x regular/light edges, TsCrash write+verify) on build N (arm new)
# and, with ARMS="new ref", on O (ref = af98f36528). JDK 25, cores 14-15 nice 19, one container at a time (run1-data.sh keeps /d across write and verify). Output out/crash-hunt/.
S=$(cd "$(dirname "$0")" && pwd); W=$HOME/build-scratch/sweep-af98-w; mkdir -p "$S/out/crash-hunt" "$W/data"; F=$S/../fresh-code-diff-20261010/src
declare -A LIB=( [new]=$HOME/build-scratch/jars-a77e4fef37/arcadedb-lib [ref]=$HOME/build-scratch/jars-af98f36528/arcadedb-lib )
run() { local name=$1 src=$2 arm=$3; shift 3
  XMX=${XMX:-1536m} MEM=${MEM:-2g} TMO=900 "$S/run1-data.sh" "$F/$src.java" "${LIB[$arm]}" 25 "$S/out/crash-hunt/$name-$arm" "$@" >/dev/null 2>&1; echo "$(date +%T) $name $arm rc=$?"; }
for arm in ${1:-new}; do
  for mode in OFF SYNCHRONOUS ASYNCHRONOUS; do for fl in regular light; do
    D=$W/data/crash-$arm-$mode-$fl; rm -rf "$D"; mkdir -p "$D"
    for cyc in 1; do
      DATA=$D KILLAFTER=$((15 + RANDOM % 25)) run gavcrash-w$cyc-$mode-$fl GavCrash $arm @D@ write $mode $fl
      last=$(grep COMMITTED "$S/out/crash-hunt/gavcrash-w$cyc-$mode-$fl-$arm.txt" | tail -1 | awk '{print $2}')
      DATA=$D run gavcrash-v$cyc-$mode-$fl GavCrash $arm @D@ verify $mode $fl "${last:--1}"
    done
    rm -rf "$D"
  done; done
  D=$W/data/tscrash-$arm; rm -rf "$D"; mkdir -p "$D"
  for cyc in 1 2 3; do
    DATA=$D KILLAFTER=$((12 + RANDOM % 20)) run tscrash-w$cyc TsCrash $arm @D@ write
    last=$(grep COMMITTED "$S/out/crash-hunt/tscrash-w$cyc-$arm.txt" | tail -1 | awk '{print $2}')
    DATA=$D run tscrash-v$cyc TsCrash $arm @D@ verify "${last:--1}"
  done
  rm -rf "$D"
done
echo CRASH-HUNT-DONE
