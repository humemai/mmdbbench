#!/usr/bin/env bash
# 2026-10-10 additions, correctness/stdout pass: list-d.txt on both arms and both JDKs through wrap.sh, then the kill -9 harness. Run under taskset -c 10-11.
S=$(cd "$(dirname "$0")" && pwd); H=$HOME/build-scratch
declare -A LIB=([base]=$H/jars-af98f36528/arcadedb-lib [new]=$H/jars-a77e4fef37/arcadedb-lib)
export RUN1=$S/wrap.sh
for J in 25 21; do for ARM in new; do "$S/queue.sh" "$S/list-d.txt" "${LIB[$ARM]}" $ARM $J; done; done
[ -z "${SKIP_BIG:-}" ] && "$S/crash.sh" 4 25
"$S/cleanup_sweep.sh"
echo CHAIN-D-DONE
