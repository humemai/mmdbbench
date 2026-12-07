#!/usr/bin/env bash
# run_vom.sh JARS TAG (2026-11-03): run.sh for tools/verify_on_merge.sh, which hands {JARS} = ~/build-scratch/jars-<sha10>/arcadedb-lib; the full SHA run.sh checks comes from that build's BUILD-INFO.txt.
set -u
J=$1; T=$2; S=$(grep -o 'commit[^0-9a-f]*[0-9a-f]\{40\}' "$(dirname "$J")/BUILD-INFO.txt" | grep -o '[0-9a-f]\{40\}$' | head -1)
[ ${#S} -eq 40 ] || { echo "run_vom: no commit in $(dirname "$J")/BUILD-INFO.txt"; exit 1; }
echo "run_vom: $T -> $S"
cd "$(dirname "$0")" && SHA=$S CPUS=${CPUS:-8,9} ./run.sh
