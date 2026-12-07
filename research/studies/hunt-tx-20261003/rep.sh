#!/usr/bin/env bash
# rep.sh N JAVA LIB JDK TIMEOUT args...   -> prints RESULT lines for N runs, plus a tally
n=$1; J=$2; L=$3; K=$4; TO=$5; shift 5
cd "$(dirname "$0")"
fail=0; ok=0; other=0
for i in $(seq 1 $n); do
  out=$(timeout "$TO" ./run.sh "$J" "$L" "$K" "$@" 2>&1)
  rc=$?
  line=$(echo "$out" | grep "^RESULT" | head -1)
  if [ $rc = 124 ]; then echo "run $i: TIMEOUT"; other=$((other+1));
  elif echo "$line" | grep -q FAIL; then fail=$((fail+1)); echo "run $i: $line"; echo "$out" | grep -E "MISMATCH|failed ops" | head -${SHOW:-4} | cut -c1-300;
  elif echo "$line" | grep -q OK; then ok=$((ok+1)); [ -n "$VERBOSE" ] && echo "run $i: $line";
  else other=$((other+1)); echo "run $i: NO RESULT"; echo "$out" | tail -8; fi
done
echo "TALLY $J $L jdk$K [$*] JOPTS=[$JOPTS] CPUS=${CPUS:-4-15}: fail=$fail ok=$ok other=$other of $n"
