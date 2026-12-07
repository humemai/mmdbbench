#!/usr/bin/env bash
# verify2.sh: the runs added after verify.sh started: Extra9051 on after/JDK 25 again (its first compile there failed on a
# missing import, fixed before the other arms ran), and Extra9051Depth (deepest nesting that runs, per kind) on before
# and after, both JDKs. Same run1.sh, same arms.
set -u
V=$(cd "$(dirname "$0")" && pwd)
declare -A LIB=( [before]=$HOME/hunt-work/verify-8992-8995/lib-0bb737d458 [after]=$HOME/hunt-work/verify-9158/lib-eba27561b8 )
"$V/run1.sh" "$V/Extra9051.java" "${LIB[after]}" 25 "$V/out/Extra9051.after-25"; echo "Extra9051 after 25 rc=$?"
JOPTS=-Darcadedb.cypher.maxClauses=20000 "$V/run1.sh" "$V/Extra9051.java" "${LIB[after]}" 25 "$V/out/Extra9051.after-mc20000-25"; echo "Extra9051 after-mc20000 25 rc=$?"
for ARM in after before; do for JDK in 25 21; do
  "$V/run1.sh" "$V/Extra9051Depth.java" "${LIB[$ARM]}" "$JDK" "$V/out/Extra9051Depth.$ARM-$JDK"; echo "Extra9051Depth $ARM $JDK rc=$?"
done; done
