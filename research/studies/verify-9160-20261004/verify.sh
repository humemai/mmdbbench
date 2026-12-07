#!/usr/bin/env bash
# verify.sh: #9146, fixed by PR #9160 (merge 1b1ae3e477). #9123, #9124, and #9125 in the same PR were opened by a maintainer, not by us: skipped.
# Arms: before = 0bb737d458 (engine stamp 0bb737d458; CI run 37200991129; does not contain 1782b87a05, the #9146 commit);
#       after  = 1b1ae3e477, the #9160 merge itself (CI run 37207608826, BUILD-INFO names the commit, HA shaded jar left out).
#       The after arm also holds #9163, #9155, #9158, #9118, and the #9021 fix: a difference is attributed only where the PR explains it.
# Filed repro compiled unchanged (byte-identical to the issue code block, out/codeblock-identity.txt): ../hunt-gremlin-20261004/Repro6.java,
# with Apache TinkerGraph 3.8.2 (tinkergraph-gremlin-3.8.2.jar of the Gremlin hunt) as CLIB; the Gremlin plugin is in the distribution.
# Run under taskset -c 12-15. Outputs: out/<Class>.<arm>-<jdk>.{txt,raw,stderr}
set -u
V=$(cd "$(dirname "$0")" && pwd); P=$V/..
TG=$HOME/build-scratch/hunt-gremlin/lib-tg
declare -A LIB=( [before]=$HOME/hunt-work/verify-8992-8995/lib-0bb737d458 [after]=$HOME/hunt-work/verify-9163/lib-1b1ae3e477 )
ARMS=${ARMS:-after before}
for ARM in $ARMS; do
  for JDK in 25 21; do
    CLIB=$TG "$V/run1.sh" "$P/hunt-gremlin-20261004/Repro6.java" "${LIB[$ARM]}" "$JDK" "$V/out/Repro6.$ARM-$JDK"
    echo "Repro6 $ARM $JDK rc=$?"
    "$V/run1.sh" "$V/Extra9146.java" "${LIB[$ARM]}" "$JDK" "$V/out/Extra9146.$ARM-$JDK"
    echo "Extra9146 $ARM $JDK rc=$?"
  done
done
