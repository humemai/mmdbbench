#!/usr/bin/env bash
# batch.sh JAVA LIB JDK TIMEOUT -- "args1" "args2" ...
J=$1; L=$2; K=$3; TO=$4; shift 5
cd "$(dirname "$0")"
for cfg in "$@"; do
  echo "== $J $L jdk$K : $cfg"
  timeout "$TO" ./run.sh "$J" "$L" "$K" $cfg 2>&1 | grep -v "terminally deprecated\|polyglot engine"
  rc=${PIPESTATUS[0]}; [ "$rc" = 124 ] && echo "TIMEOUT after $TO s"
done
