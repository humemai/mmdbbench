#!/usr/bin/env bash
# harness.sh: re-run the Cypher hunt's random-graph differential (CyHarness, plain mode) for all ten rounds (s1-s5 hold
# the parenthesized-literal, simple CASE, and code-point queries; t1-t5 are the second query family) on
# before (0bb737d458) and after (eba27561b8), JDK 25 and 21. Neo4j 2026.08.1 answers come from the hunt's archived
# out/<round>-neo4j.jsonl, extracted to ~/hunt-work/verify-9158/harness/.
# Result files: ~/hunt-work/verify-9158/harness/<round>-<arm>-<jdk>.jsonl; run logs: out/harness/run-<round>-<arm>-<jdk>.*
set -u
V=$(cd "$(dirname "$0")" && pwd); H=$V/../hunt-cypher-20261003; D=$HOME/hunt-work/verify-9158/harness
declare -A LIB=( [before]=$HOME/hunt-work/verify-8992-8995/lib-0bb737d458 [after]=$HOME/hunt-work/verify-9158/lib-eba27561b8 )
mkdir -p "$V/out/harness"
for R in s1 s2 s3 s4 s5 t1 t2 t3 t4 t5; do
  for ARM in after before; do
    for JDK in 25 21; do
      "$V/run1.sh" "$H/CyHarness.java" "${LIB[$ARM]}" "$JDK" "$V/out/harness/run-$R-$ARM-$JDK" \
        "/h/rounds/$R/g.json" "/h/rounds/$R/all.jsonl" "/o/$R-$ARM-$JDK.jsonl" plain
      echo "$R $ARM $JDK rc=$? lines=$(wc -l < "$D/$R-$ARM-$JDK.jsonl" 2>/dev/null)"
    done
  done
done
