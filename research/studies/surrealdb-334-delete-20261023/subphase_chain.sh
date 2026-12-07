#!/usr/bin/env bash
# Which part of the read phase makes 3.3.4 leave deleted rows behind? (all-on: 6 of 12; no reads: 0 of 12.)
# Each step: 10 runs on 3.3.4 with the all-on settings and only the named read sub-phase. ONE quiet_build job; a failed step stops the chain.
# Done-line: CHAIN-DONE.
set -u; H=$(cd "$(dirname "$0")" && pwd)
ALL="MEM=4g CPUSET=8-11 NET=1 CLIENT=container SCANS=1 RUNS=10"
step() { local tag=$1; shift; echo "$(date +%T) STEP $tag: $*"; env $ALL "$@" TAG=$tag bash "$H/bisect.sh"; local rc=$?; [ "$rc" = 0 ] || { echo "$(date +%T) STEP $tag FAILED rc=$rc"; echo "$(date +%T) CHAIN-DONE rc=1"; exit 1; }; grep SUMMARY "$H/bisect-$tag.txt" 2>/dev/null || tail -1 "$H/bisect-$tag.txt"; }
step sub-hop3f READS=hop3f
step sub-sleep READS=sleep
step sub-warmup READS=warmup
step sub-timednohop3f READS=timed-nohop3f
echo "$(date +%T) CHAIN-DONE rc=0"
