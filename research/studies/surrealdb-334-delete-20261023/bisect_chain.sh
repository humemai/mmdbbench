#!/usr/bin/env bash
# Drop one piece of the all-on configuration at a time (all-on: 6 of 12 runs on 3.3.4 left rows behind, 2026-10-24 00:46).
# Each step: 12 runs on 3.3.4. Runs inside ONE quiet_build job; a step that fails stops the chain. Done-line: CHAIN-DONE.
set -u; H=$(cd "$(dirname "$0")" && pwd)
ALL="MEM=4g CPUSET=8-11 NET=1 CLIENT=container READS=1 SCANS=1"
step() { local tag=$1; shift; echo "$(date +%T) STEP $tag: $*"; env $ALL "$@" TAG=$tag bash "$H/bisect.sh" || { echo "$(date +%T) STEP $tag FAILED rc=$?"; echo CHAIN-DONE rc=1; exit 1; }; grep SUMMARY "$H/bisect-$tag.txt" 2>/dev/null || tail -1 "$H/bisect-$tag.txt"; }
step noreads READS=0
step noscans SCANS=0
step mem2g MEM=2g
step hostclient CLIENT=host NET=0
step nopin CPUSET=
echo "$(date +%T) CHAIN-DONE rc=0"
