#!/usr/bin/env bash
# REMOVE WHEN: the sql-writes candidates are filed or dropped.
# run_builds.sh CASES BASEPREFIX : re-run only the ArcadeDB stage of a finished run_all.sh on the other builds / JDK 21 (main/JDK21, 26.10.2/JDK25, 26.10.2/JDK21),
# reusing BASEPREFIX.duck.jsonl and BASEPREFIX.lite.jsonl (same case file), then compare.  Output prefixes: BASEPREFIX-<jdk>-<tag>
set -u
F=$(cd "$(dirname "$0")" && pwd); cd "$F"; C=$1; B=$2
MAIN=$HOME/build-scratch/jars-a759246daa/arcadedb-lib; REL=$HOME/build-scratch/jars-e5040d0339/arcadedb-lib
for cfg in "21 main $MAIN" "25 rel $REL" "21 rel $REL"; do
  set -- $cfg; P="$B-$1-$2"
  for v in "arc prop 0" "arci prop 1" "arcc catch 0" "arcci catch 1"; do
    set -- $cfg $v
    JDK=$1 TAG=$2 LIB=$3 ./arcw.sh "$C" "$P.$4.jsonl" $5 $6 > "$P.$4.log" 2>&1
  done
  set -- $cfg
  cp "$B.duck.jsonl" "$P.duck.jsonl"; cp "$B.lite.jsonl" "$P.lite.jsonl"
  python3 -I compare_w.py "$C" "$P" -v > "$P.counts.txt" 2>&1
done
echo finished > "$B.builds.done"
