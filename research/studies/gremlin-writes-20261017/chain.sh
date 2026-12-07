#!/usr/bin/env bash
# REMOVE WHEN: the gremlin-writes candidates are filed or dropped.
# chain.sh: min cases + DurProbe on every build/JDK, then the full case files (tx mode only) on the other three build/JDK combinations. Sequential, cores 12-15.
cd "$(dirname "$0")"
dur_main=$(./dur.sh jars-a759246daa 25 dur-main25 >/dev/null 2>&1; echo)
for b in "jars-a759246daa 21 main21" "jars-e5040d0339 25 v26102-25" "jars-e5040d0339 21 v26102-21"; do
  set -- $b; CASES_IN=out/min-cases.jsonl ./rerun.sh $1 $2 min-$3 > /dev/null 2>&1; ./dur.sh $1 $2 dur-$3 > /dev/null 2>&1
done
echo finished-min-and-dur > out/chain.stage1
for b in "jars-a759246daa 21 main21" "jars-e5040d0339 25 v26102-25" "jars-e5040d0339 21 v26102-21"; do
  set -- $b; MODES=tx CASES_IN=out/main25/cases.jsonl ./rerun.sh $1 $2 full-$3 > /dev/null 2>&1; MODES=tx CASES_IN=out/set2-25/cases.jsonl ./rerun.sh $1 $2 set2-$3 > /dev/null 2>&1
done
echo finished > out/chain.done
