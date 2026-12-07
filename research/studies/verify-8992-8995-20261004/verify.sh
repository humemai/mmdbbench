#!/usr/bin/env bash
# verify.sh: #8992 (PR #9119, merge 0bb737d458) and #8995 (PR #9120, merge 51b35a9629), tested at 0bb737d458 (contains both).
# Arms: before = upstream main 98a1fd8134 (engine stamp aad6c99673), the parent of the two fixes apart from one docs commit;
#       oct = 417314c18d (named under "Versions affected" in both issues);
#       after = 0bb737d458 (CI run 37200991129, BUILD-INFO names the commit).
# Filed repros compiled from ../hunt-cypher-20261003 unchanged (byte-identical to the issue code blocks).
# Outputs: out/<Class>.<arm>-<jdk>.{txt,raw,stderr}
set -u
V=$(cd "$(dirname "$0")" && pwd); H=$V/../hunt-cypher-20261003
declare -A LIB=( [before]=$HOME/build-scratch/hunt-schema/lib-98a1 [oct]=$HOME/build-scratch/hunt-schema/lib-oct [after]=$HOME/hunt-work/verify-8992-8995/lib-0bb737d458 )
for ARM in before oct after; do
  for JDK in 25 21; do
    for SRC in "$H/LabelExpressions.java" "$H/AllShortestParallel.java" "$V/Extra8992.java" "$V/Extra8995.java"; do
      C=$(basename "$SRC" .java)
      "$V/run1.sh" "$SRC" "${LIB[$ARM]}" "$JDK" "$V/out/$C.$ARM-$JDK"
      echo "$C $ARM $JDK rc=$?"
    done
  done
done
