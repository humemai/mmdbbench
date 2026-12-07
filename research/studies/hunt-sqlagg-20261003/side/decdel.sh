#!/usr/bin/env bash
cd "$(dirname "$0")/.."
while IFS='|' read -r a b; do
  [ -z "$a" ] && continue
  echo "### $a  delete: $b"
  CPUS=${CPUS:-0-3} ./run.sh side/DecDelete.java ${LIB:-main} ${JDK:-25} "$a" "$b" 2>&1 | grep -v "stderr\]"
done
