#!/usr/bin/env bash
# REMOVE WHEN: the cypher-writes candidates are filed or dropped.
# run_builds.sh CASES BASEPREFIX : re-run only the ArcadeDB stage of a finished run_all.sh on the other builds / JDK 21,
# reusing BASEPREFIX.neo.jsonl and BASEPREFIX.lad.jsonl (same case file), then compare. Output prefixes: BASEPREFIX-<jdk>-<tag>
set -u
F=$(cd "$(dirname "$0")" && pwd); cd "$F"; C=$1; B=$2
MAIN=$HOME/build-scratch/jars-a759246daa/arcadedb-lib; REL=$HOME/build-scratch/jars-e5040d0339/arcadedb-lib
for cfg in "21 main $MAIN" "25 rel $REL" "21 rel $REL"; do
  set -- $cfg; P="$B-$1-$2"
  JDK=$1 TAG=$2 LIB=$3 ./arc2.sh "$C" "$P.arc.jsonl" tx > "$P.arc.log" 2>&1
  JDK=$1 TAG=$2 LIB=$3 ./arc2.sh "$C" "$P.arcauto.jsonl" auto > "$P.arcauto.log" 2>&1
  cp "$B.neo.jsonl" "$P.neo.jsonl"; cp "$B.lad.jsonl" "$P.lad.jsonl"
  python3 -I compare_w.py "$C" "$P" > "$P.counts.txt" 2>&1
done
echo finished > "$B.builds.done"
