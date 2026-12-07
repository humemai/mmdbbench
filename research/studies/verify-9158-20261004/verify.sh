#!/usr/bin/env bash
# verify.sh: #8994, #8996, #8998, and #9051, all fixed by PR #9158 (merge eba27561b8), tested at eba27561b8.
# Arms: before = upstream main 0bb737d458 (main before #9163 and #9158; CI run 37200991129);
#       oct = 417314c18d (named under "Versions affected" in all four issues);
#       after = eba27561b8 (CI run 37207375965, BUILD-INFO names the commit).
# Filed repros compiled unchanged (byte-identical to the issue code blocks): ParenthesizedLiteral, SimpleCaseList,
# StringCodePoints from ../hunt-cypher-20261003, CypherNestSoe from ../hunt-parser-20261003/final.
# Extra9051 runs twice: default settings, and with -Darcadedb.cypher.maxClauses=20000 (arm suffix -mc20000).
# Outputs: out/<Class>.<arm>-<jdk>.{txt,raw,stderr}
set -u
V=$(cd "$(dirname "$0")" && pwd); H=$V/../hunt-cypher-20261003; P=$V/../hunt-parser-20261003/final
declare -A LIB=( [before]=$HOME/hunt-work/verify-8992-8995/lib-0bb737d458 [oct]=$HOME/build-scratch/hunt-schema/lib-oct [after]=$HOME/hunt-work/verify-9158/lib-eba27561b8 )
for ARM in ${ARMS:-after before oct}; do
  for JDK in 25 21; do
    for SRC in "$H/ParenthesizedLiteral.java" "$H/SimpleCaseList.java" "$H/StringCodePoints.java" "$P/CypherNestSoe.java" \
               "$V/Extra8994.java" "$V/Extra8996.java" "$V/Extra8998.java" "$V/Extra9051.java"; do
      C=$(basename "$SRC" .java)
      "$V/run1.sh" "$SRC" "${LIB[$ARM]}" "$JDK" "$V/out/$C.$ARM-$JDK"
      echo "$C $ARM $JDK rc=$?"
    done
    JOPTS=-Darcadedb.cypher.maxClauses=20000 "$V/run1.sh" "$V/Extra9051.java" "${LIB[$ARM]}" "$JDK" "$V/out/Extra9051.$ARM-mc20000-$JDK"
    echo "Extra9051 $ARM-mc20000 $JDK rc=$?"
  done
done
