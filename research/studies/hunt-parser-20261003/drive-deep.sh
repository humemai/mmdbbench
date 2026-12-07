#!/usr/bin/env bash
# drive-deep.sh LIB JDK LANG TAG: runs PFuzz deep, restarting after each hang (exit 3) at the next case id.
HERE=$(cd "$(dirname "$0")" && pwd)
LIB=$1; JDK=$2; LANG_=$3; TAG=$4; FROM=${5:-0}
while :; do
  CPUS=${CPUS:-8-11} $HERE/run-p.sh $HERE/PFuzz.java $LIB $JDK deep $LANG_ $TAG $FROM >> $HERE/out/$TAG.stdout 2>&1
  rc=$?
  if [ $rc = 3 ]; then c=$(grep -a '^HANG case=' $HERE/out/$TAG.log | tail -1 | sed -E 's/HANG case=(-?[0-9]+).*/\1/'); FROM=$((c + 1)); echo "restart from $FROM" >> $HERE/out/$TAG.stdout
  else echo "finished rc=$rc" >> $HERE/out/$TAG.stdout; break; fi
done
