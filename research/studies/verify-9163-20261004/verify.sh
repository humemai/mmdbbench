#!/usr/bin/env bash
# verify.sh: #9032, #9037, #9038, #9039, #9040, all fixed by PR #9163 (merge 80ae6c140f, upstream main on 2026-10-04).
# Arms: before = 0bb737d458, the merge's first parent (engine stamp 0bb737d458; CI run 37200991129);
#       oct    = 417314c18d (named under "Versions affected" in all five issues; engine stamp 417314c18d);
#       after  = 80ae6c140f (CI run 37206212816, BUILD-INFO names the commit, HA shaded jar left out).
# Filed repros compiled unchanged from ../hunt-sqlmeta-20261003/repro and ../hunt-bindings-engine-20261003/repro
# (byte-identical to the issue code blocks, out/codeblock-identity.txt). Extra*.java are probes next to the issues.
# #9037 also runs the filed second command (-Duser.timezone=Asia/Seoul, second argument "jvm") and the Los Angeles one.
# Run under taskset -c 12-15. Outputs: out/<Class>[.<tz>].<arm>-<jdk>.{txt,raw,stderr}
set -u
V=$(cd "$(dirname "$0")" && pwd)
S=$V/../hunt-sqlmeta-20261003/repro; B=$V/../hunt-bindings-engine-20261003/repro
declare -A LIB=( [before]=$HOME/hunt-work/verify-8992-8995/lib-0bb737d458 [oct]=$HOME/build-scratch/hunt-schema/lib-oct [after]=$HOME/hunt-work/verify-9163/lib-80ae6c140f )
ARMS=${ARMS:-after before oct}
for ARM in $ARMS; do
  for JDK in 25 21; do
    for SRC in "$S/InNullThroughIndex.java" "$B/DateToJsonTimeZone.java" "$B/ReadAfterClose.java" "$B/GraphBatchAfterFailedVertex.java" \
        "$B/CreateVerticesLeavesTransaction.java" "$V/Extra9032.java" "$V/Extra9037.java" "$V/Extra9039.java" "$V/Extra9040.java"; do
      C=$(basename "$SRC" .java)
      "$V/run1.sh" "$SRC" "${LIB[$ARM]}" "$JDK" "$V/out/$C.$ARM-$JDK"
      echo "$C $ARM $JDK rc=$?"
    done
    for TZ in Asia/Seoul America/Los_Angeles; do
      JVMFLAGS="-Duser.timezone=$TZ" "$V/run1.sh" "$B/DateToJsonTimeZone.java" "${LIB[$ARM]}" "$JDK" "$V/out/DateToJsonTimeZone.${TZ#*/}.$ARM-$JDK" jvm
      echo "DateToJsonTimeZone $TZ $ARM $JDK rc=$?"
    done
  done
done
