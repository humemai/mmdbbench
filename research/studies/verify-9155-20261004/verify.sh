#!/usr/bin/env bash
# verify.sh: #8997, #9010, #9028, all fixed by PR #9155 (merge c7b93c8fab).
# Arms: before = 0bb737d458 (engine stamp 0bb737d458; CI run 37200991129; an ancestor of c7b93c8fab, which it does not contain);
#       after  = 1b1ae3e477, upstream main, the #9160 merge, which contains c7b93c8fab (compare c7b93c8fab...1b1ae3e477: ahead 12,
#                behind 0); CI run 37207608826, BUILD-INFO names the commit, HA shaded jar left out.
#       The after arm also holds #9163, #9158, #9160, #9118, and the #9021 fix: a difference is attributed only where the PR explains it.
# Filed repros compiled unchanged (byte-identical to the issue code blocks, out/codeblock-identity.txt):
#   ../hunt-cypher-20261003/DeleteNodeAndRels.java, ../hunt-protocol-20261003/repro/BoltNodeId.java, ../hunt-schema-20261003/repro/ScalarIntoListOf.java
# The Bolt programs run with the Neo4j Java driver 6.3.0 jar set of the protocol hunt (CLIB). Run under taskset -c 12-15.
# Outputs: out/<Class>[.<variant>].<arm>-<jdk>.{txt,raw,stderr}
set -u
V=$(cd "$(dirname "$0")" && pwd); P=$V/..
CL=$HOME/build-scratch/hunt-proto/clientdeps/lib
declare -A LIB=( [before]=$HOME/hunt-work/verify-8992-8995/lib-0bb737d458 [after]=$HOME/hunt-work/verify-9163/lib-1b1ae3e477 )
ARMS=${ARMS:-after before}
for ARM in $ARMS; do
  for JDK in 25 21; do
    for SRC in "$P/hunt-cypher-20261003/DeleteNodeAndRels.java" "$P/hunt-schema-20261003/repro/ScalarIntoListOf.java" "$V/Extra8997.java" "$V/Extra9028.java"; do
      C=$(basename "$SRC" .java)
      "$V/run1.sh" "$SRC" "${LIB[$ARM]}" "$JDK" "$V/out/$C.$ARM-$JDK"
      echo "$C $ARM $JDK rc=$?"
    done
    for SRC in "$P/hunt-protocol-20261003/repro/BoltNodeId.java" "$V/Extra9010.java"; do
      C=$(basename "$SRC" .java)
      CLIB=$CL "$V/run1.sh" "$SRC" "${LIB[$ARM]}" "$JDK" "$V/out/$C.$ARM-$JDK"
      echo "$C $ARM $JDK rc=$?"
    done
    CLIB=$CL JVMFLAGS="-Darcadedb.opencypher.idBucketBits=20" "$V/run1.sh" "$V/Extra9010.java" "${LIB[$ARM]}" "$JDK" "$V/out/Extra9010.bits20.$ARM-$JDK"
    echo "Extra9010 bits20 $ARM $JDK rc=$?"
  done
done
