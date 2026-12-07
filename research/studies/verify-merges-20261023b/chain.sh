#!/usr/bin/env bash
# REMOVE WHEN: see mvn_job.sh. Waits for each probe's prerequisites, then runs it behind quiet_build (NEED_GB=4 JOB_MEM_GB=5, servers pinned to 8-11). Ends with logs/all.done.
N=$(cd "$(dirname "$0")" && pwd); L=$N/logs; T=$N/../../tools/quiet_build.sh; V=$HOME/build-scratch/vmb
ok() { for s in "$@"; do grep -qs "dist ok" $L/$s-jdk21-dist.state || return 1; done; }
dead() { # a prerequisite job ended without a dist
  for s in "$@"; do grep -qs "^[0-9:]* done" $L/$s-jdk21-dist.state && ! grep -qs "dist ok" $L/$s-jdk21-dist.state && return 0; done; return 1; }
pending="mongo:486af00a9f,e1aa2ba9b0 studio:3ff2a7c,04cfdd9693 openapi:486af00a9f,04cfdd9693"
while [ -n "$pending" ]; do
  rest=""
  for p in $pending; do part=${p%%:*}; req=${p#*:}; reqs=${req//,/ }
    if [ $part = openapi ] && ! { [ -f $L/native.done ] && ok $reqs; }; then
      if [ -f $L/native.done ] && dead $reqs; then echo "$part skipped: dist missing" > $L/probe-$part.skipped; else rest="$rest $p"; fi; continue; fi
    if [ $part != openapi ] && ! ok $reqs; then dead $reqs && echo "$part skipped: dist missing" > $L/probe-$part.skipped || rest="$rest $p"; continue; fi
    NEED_GB=4 JOB_MEM_GB=5 HEAVY_CPUS=8-11 bash $T bash $N/probe.sh $part > $L/probe-$part.out 2>&1
  done
  pending=$rest; sleep 20
done
touch $L/all.done
