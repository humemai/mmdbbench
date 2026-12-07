#!/usr/bin/env bash
# REMOVE WHEN: the verification comment for ArcadeData/arcadedb#10572 is posted or dropped.
# usage: chain.sh BASE10 HEAD10: base probes now, then wait for the head engine jar (build_head.sh behind quiet_build.sh), head probes, report.py. Marker files: logs/chain.state (progress), logs/chain.done (end).
cd "$(dirname "$0")"; BASE=$1; HEAD=$2
probes() { for J in 25 21; do ./run.sh $1 $J RoStale; ./run.sh $1 $J RoExtra cases; ./run.sh $1 $J Tx10346; ./run_romount.sh $1 $J; done; }
echo "base probes start $(date +%T)" > logs/chain.state; probes $BASE; echo "base probes done $(date +%T); waiting for build-$HEAD.done" >> logs/chain.state
until [ -f logs/build-$HEAD.done ]; do
  if ! pgrep -f "[b]uild_head.sh .*$HEAD" > /dev/null && [ ! -f logs/build-$HEAD.log ]; then echo "build process gone without a log $(date +%T)" >> logs/chain.state; touch logs/chain.done; exit 1; fi
  sleep 20; done
grep -q "engine ok" logs/build-$HEAD.out || { echo "head engine NOT BUILT $(date +%T); see logs/build-$HEAD.log" >> logs/chain.state; touch logs/chain.done; exit 1; }
echo "head probes start $(date +%T)" >> logs/chain.state; probes $HEAD; python3 report.py $BASE $HEAD >> logs/chain.state 2>&1
echo "all done $(date +%T)" >> logs/chain.state; touch logs/chain.done
