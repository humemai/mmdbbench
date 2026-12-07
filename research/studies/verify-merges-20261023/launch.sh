#!/usr/bin/env bash
# REMOVE WHEN: see vm_job.sh. Queues the six merges behind tools/quiet_build.sh (NEED_GB=6, container cap 7g = JOB_MEM_GB, cores 4,5,8-15: never 6-7) and starts watch.sh.
D=$(cd "$(dirname "$0")" && pwd); T=$D/../../tools/quiet_build.sh; mkdir -p $D/logs; cd $D
for s in c0f96479da 990b2127b1 93a5781ed5 d8ea9ec589 98263fb1ad e382db4fbc; do
  rm -f logs/$s.done; : > logs/$s.qb.out
  NEED_GB=6 JOB_MEM_GB=7 HEAVY_CPUS=4,5,8-15 setsid nohup bash $T bash $D/vm_job.sh $s > logs/$s.qb.out 2>&1 < /dev/null &
done
rm -f logs/all.done; setsid nohup bash $D/watch.sh > logs/watch.out 2>&1 < /dev/null &
date -Is > logs/LAUNCHED
