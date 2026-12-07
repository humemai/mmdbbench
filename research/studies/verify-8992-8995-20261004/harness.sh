#!/usr/bin/env bash
# harness.sh: re-run the hunt's random-graph differential (CyHarness, plain mode) for rounds s1-s5, the rounds whose
# query sets hold the allShortestPaths and label-expression queries, on before (98a1fd8134) and after (0bb737d458), JDK 25 and 21.
# Neo4j answers come from the hunt's archived out/<round>-neo4j.jsonl (Neo4j 2026.08.1), copied to out/harness/.
# Outputs: out/harness/<round>-<arm>-<jdk>.jsonl (+ .txt/.raw/.stderr run logs); the .jsonl files are archived in out/harness-jsonl.tar.zst
set -u
V=$(cd "$(dirname "$0")" && pwd); H=$V/../hunt-cypher-20261003
declare -A LIB=( [before]=$HOME/build-scratch/hunt-schema/lib-98a1 [after]=$HOME/hunt-work/verify-8992-8995/lib-0bb737d458 )
mkdir -p "$V/out/harness"
for R in s1 s2 s3 s4 s5; do
  for ARM in after before; do
    for JDK in 25 21; do
      "$V/run1.sh" "$H/CyHarness.java" "${LIB[$ARM]}" "$JDK" "$V/out/harness/run-$R-$ARM-$JDK" \
        "/h/rounds/$R/g.json" "/h/rounds/$R/all.jsonl" "/o/harness/$R-$ARM-$JDK.jsonl" plain
      echo "$R $ARM $JDK rc=$? lines=$(wc -l < "$V/out/harness/$R-$ARM-$JDK.jsonl" 2>/dev/null)"
    done
  done
done
