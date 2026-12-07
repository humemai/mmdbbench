#!/usr/bin/env bash
# drive.sh LIB JDK LANG MODE TAG FROM TO MPS RNG: runs PFuzz fuzz, restarting after each hang (exit 3) at the next case id.
HERE=$(cd "$(dirname "$0")" && pwd)
LIB=$1; JDK=$2; LANG_=$3; MODE=$4; TAG=$5; FROM=$6; TO=$7; MPS=$8; RNG=$9
while :; do
  CPUS=${CPUS:-8-11} $HERE/run-p.sh $HERE/PFuzz.java $LIB $JDK fuzz $LANG_ $MODE $FROM $TO $MPS $RNG $TAG >> $HERE/out/$TAG.stdout 2>&1
  rc=$?
  if [ $rc = 3 ]; then
    c=$(grep -a '^HANG case=' $HERE/out/$TAG.log | tail -1 | sed -E 's/HANG case=(-?[0-9]+).*/\1/')
    if [ "$c" -lt 0 ] 2>/dev/null; then s=$(( (-c - 1000) )); FROM=$(( (s + 1) * MPS )); else FROM=$((c + 1)); fi
    echo "restart from $FROM" >> $HERE/out/$TAG.stdout
  else
    echo "finished rc=$rc" >> $HERE/out/$TAG.stdout; break
  fi
done
