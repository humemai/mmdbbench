#!/usr/bin/env bash
# verify.sh: #9029 (PR #9129, merge 422a5f6e9c, tested there); #9021 (PR #9126, merge 0ef18778d7), #9023 (PR #9127, merge 2e09816904), and the MongoDB wire issues #9065, #9136,
# #9137, #9138, #9139 (PR #9156, merge 4990425cc1), all tested at upstream main 2e09816904, which contains the three merges.
# Arms: before = main 0bb737d458 (an ancestor of all three merges; CI build, BUILD-INFO names the commit);
#       after  = main 2e09816904 (CI run 37208863236, full distribution with mongodbw and gremlin, ha-raft shaded jar left out);
#       r2691  = the 26.9.1 release jars (stamp 9cea8e848f), named under "Versions affected" in #9065, run for #9065 only
#                because inserts into a missing collection already work at 0bb737d458 (ONLY=... selects the sources).
#       after422a = main 422a5f6e9c (CI run 37209355941), the #9129 merge for #9029 (PR #9129), one commit after 2e09816904;
#                all sources re-run on it.
# Filed repros compiled unchanged (byte-identical to the issue code blocks); Extra*.java check the PR and closing-comment claims;
# Repro1.java (hunt-gremlin) is the unposted Gremlin comment candidate for #9021.
# Outputs: out/<Class>.<arm>-<jdk>.{txt,raw,stderr}. Usage: verify.sh [ARM...] (default: before after)
set -u
V=$(cd "$(dirname "$0")" && pwd); R=$V/..
declare -A LIB=( [before]=$HOME/hunt-work/verify-8992-8995/lib-0bb737d458 [after]=$HOME/hunt-work/verify-batch3/lib-2e09816904
                 [r2691]=$HOME/build-scratch/hunt-schema/lib-2691 [after422a]=$HOME/hunt-work/verify-batch3/lib-422a5f6e9c )
SRCS=( "$R/hunt-schema-20261003/repro/IntegerIndexFractionalOperand.java" "$V/Extra9021.java" "$R/hunt-gremlin-20261004/Repro1.java"
       "$R/hunt-schema-20261003/repro/ReadonlyArrayProperty.java" "$V/Extra9023.java"
       "$R/hunt-sqlmeta-20261003/repro/IndexRangePartnerIsColumn.java" "$V/Extra9029.java"
       "$R/hunt-plugins-20261003/mongo/MongoImplicitCreate.java" "$V/Extra9065.java"
       "$R/hunt-mongo2-20261004/MongoTypeBracketing.java" "$R/hunt-mongo2-20261004/MongoArrayElements.java"
       "$R/hunt-mongo2-20261004/MongoNestedExists.java" "$R/hunt-mongo2-20261004/MongoDottedCollection.java" )
[ -n "${ONLY:-}" ] && SRCS=( $ONLY )
ARMS=( "$@" ); [ ${#ARMS[@]} -eq 0 ] && ARMS=( before after )
for ARM in "${ARMS[@]}"; do
  for JDK in 25 21; do
    for SRC in "${SRCS[@]}"; do
      C=$(basename "$SRC" .java)
      "$V/run1.sh" "$SRC" "${LIB[$ARM]}" "$JDK" "$V/out/$C.$ARM-$JDK"
      echo "$(date +%T) $C $ARM $JDK rc=$?"
    done
  done
done
echo ALLDONE
