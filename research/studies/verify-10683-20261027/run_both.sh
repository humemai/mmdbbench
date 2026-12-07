#!/usr/bin/env bash
# run_both.sh: the #10683 check before the fix (main 888b83c926) and after it (main 1e30c60371, contains #10716), JDK 21 and 25 each; run from the MEASURE lane (MEASURE 1: alone, no timed round beside it). Output: run-both.out
H=$(cd "$(dirname "$0")" && pwd); cd "$H" || exit 1
{ echo "=== before the fix: main 888b83c926"; bash before/run.sh ~/build-scratch/jars-888b83c926/arcadedb-lib; echo "before rc=$?"
  echo "=== after the fix: main 1e30c60371"; bash after/run.sh ~/build-scratch/jars-1e30c60371/arcadedb-lib; echo "after rc=$?"; } > run-both.out 2>&1
grep -q '^after rc=0' run-both.out
