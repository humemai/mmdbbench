#!/usr/bin/env bash
cd "$(dirname "$0")/.."
LIB=${LIB:-main}; JDK=${JDK:-25}
while read -r a b c; do
  [ -z "$a" ] && continue
  echo "### $a $b $c ($LIB jdk$JDK)"
  CPUS=${CPUS:-0-3} ./run.sh side/${PROBE:-DecProbe2}.java $LIB $JDK $a $b $c 2>&1 | grep -v "stderr\]"
done
