#!/usr/bin/env bash
# list-g (targeted differentials) on both arms and both JDKs. Run under taskset -c 10-11.
S=$(cd "$(dirname "$0")" && pwd); H=$HOME/build-scratch
declare -A LIB=([base]=$H/jars-f06711687a/arcadedb-lib [new]=$H/jars-af98f36528/arcadedb-lib)
for J in 25 21; do for ARM in base new; do "$S/queue.sh" "$S/list-g.txt" "${LIB[$ARM]}" $ARM $J; done; done
echo CHAIN-G-DONE
