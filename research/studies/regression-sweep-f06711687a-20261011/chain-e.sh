#!/usr/bin/env bash
# list-e (the fresh-code hunt's programs) on both arms and both JDKs, then the kill -9 harnesses (GavCrash, TsCrash) on N only. Run under taskset -c 10-11.
S=$(cd "$(dirname "$0")" && pwd); H=$HOME/build-scratch
declare -A LIB=([base]=$H/jars-89100cb279/arcadedb-lib [new]=$H/jars-f06711687a/arcadedb-lib)
for J in 25 21; do for ARM in base new; do SKIP_TS=$([ $J = 21 ] && echo 1) "$S/queue.sh" "$S/list-e.txt" "${LIB[$ARM]}" $ARM $J; done; done
echo CHAIN-E-DONE
