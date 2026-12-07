#!/usr/bin/env bash
# list-f (targeted checks) on both arms and both JDKs. Run under taskset -c 10-11.
S=$(cd "$(dirname "$0")" && pwd); H=$HOME/build-scratch
declare -A LIB=([base]=$H/jars-89100cb279/arcadedb-lib [new]=$H/jars-f06711687a/arcadedb-lib)
for J in 25 21; do for ARM in base new; do "$S/queue.sh" "$S/list-f.txt" "${LIB[$ARM]}" $ARM $J; done; done
echo CHAIN-F-DONE
