#!/usr/bin/env bash
# chain.sh TIMEOUT_S TAG LIB JDK N EPISODES [more TAG LIB JDK N EPISODES ...]
# One run after another on cores 6-7. Per run: take the cores-6-7 flock (shared with graphbatch-caller-tx-20261005), wait for the
# memory gate (outside the timeout), then timeout TIMEOUT_S ./run.sh src/CompactionUnderLoad.java LIB JDK TAG vector N EPISODES.
cd "$(dirname "$0")"
LOCK=~/hunt-work/vector-under-load-20261005/cores67.lock; mkdir -p "$(dirname $LOCK)" out
TO=$1; shift
while [ $# -ge 5 ]; do
  TAG=$1 L=$2 J=$3 N=$4 EP=$5; shift 5
  (
    flock 9
    ./gate.sh 4
    echo "start $TAG-$L-jdk$J $(date -u +%TZ)"
    timeout $TO ./run.sh src/CompactionUnderLoad.java $L $J $TAG vector $N $EP > out/$TAG-$L-jdk$J.txt 2>&1
    echo "end $TAG-$L-jdk$J rc=$? $(date -u +%TZ)"
  ) 9>$LOCK
done
echo "chain done $(date -u +%TZ)"
