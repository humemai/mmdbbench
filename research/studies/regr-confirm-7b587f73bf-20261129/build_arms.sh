#!/usr/bin/env bash
# REMOVE WHEN: the 26.12.1 pre-release regression triage is closed. build_arms.sh SHA [SHA ...]: engine libraries for bisect arms,
# built locally by the sweep's jars.sh (CI queue stuck on 2026-11-29) with the same template library as the sweep's A and B, so
# only the engine jar differs. One build at a time, through tools/quiet_build.sh (its flag keeps timed arms from starting).
set -u
H=$(cd "$(dirname "$0")" && pwd); R=$(dirname "$H"); SWEEP=$R/regression-sweep-7b587f73bf-laptop-20261128-full
export RW_NO_CI=1 TEMPLATE_LIB=$HOME/build-scratch/jars-964f2838e1/arcadedb-lib
for s in "$@"; do
  full=$(git -C "$HOME/repos/humemai/arcadedb" rev-parse --verify "$s^{commit}") || exit 1
  echo "$(date +%T) build $s ($full)"
  bash "$SWEEP/jars.sh" "${full:0:10}" "$full" || { echo "BUILD FAILED $s"; exit 1; }
  cat "$HOME/build-scratch/tb-lib/${full:0:10}/BUILD-INFO.txt" 2> /dev/null
  echo "$(date +%T) done $s"
done
echo "ALL BUILDS DONE"
