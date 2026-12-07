#!/usr/bin/env bash
# Which single op of the read warm-up triggers the 3.3.4 delete leftover? (full warm-up 3/10; all read phase 6/12; no reads 0/12.)
# Each step: 10 runs on 3.3.4, all-on settings (MEM=4g CPUSET=8-11 NET=1 CLIENT=container SCANS=1), warm-up of ONE op only. Order: hop2, hop3f, hop1, point.
# ONE quiet_build job. Early stop: the first op that alone leaves rows in >= 3 of 10 runs ends the chain (the cheaper-to-describe minimal trigger is
# found; the later ops would only say which other ops also trigger); the stop is printed as EARLY-STOP. Done-line: CHAIN-DONE rc=N.
set -u; H=$(cd "$(dirname "$0")" && pwd)
ALL="MEM=4g CPUSET=8-11 NET=1 CLIENT=container SCANS=1 RUNS=10 VERSION=3.3.4"
for op in hop2 hop3f hop1 point; do
  tag=warm-$op
  echo "$(date +%T) STEP $tag"
  env $ALL READS=warmup-$op TAG=$tag bash "$H/bisect.sh"; rc=$?
  [ "$rc" = 0 ] || { echo "$(date +%T) STEP $tag FAILED rc=$rc"; echo "$(date +%T) CHAIN-DONE rc=1"; exit 1; }
  grep SUMMARY "$H/bisect-$tag.txt" 2>/dev/null || tail -1 "$H/bisect-$tag.txt"
  bad=$(grep '^RESULT' "$H/bisect-$tag.txt" | grep -vc 'leftover_persons=0 leftover_edges=0')
  if [ "$bad" -ge 3 ]; then echo "$(date +%T) EARLY-STOP after $op: $bad of 10 runs left rows; remaining ops not run"; break; fi
done
echo "$(date +%T) CHAIN-DONE rc=0"
