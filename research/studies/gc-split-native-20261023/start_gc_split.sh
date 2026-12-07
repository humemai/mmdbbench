#!/usr/bin/env bash
# start_gc_split.sh: detached waiter + job. Waits until the process "bash chain4.sh" (the laptop timed A/B, repros/traversal-bisect-20261023) is gone, then runs
# run_gc_split.sh through quiet_build.sh. The wait enumerates /proc/*/cmdline and compares exactly (pgrep -f would match its own shell).
# NEED_GB=12 JOB_MEM_GB=13: 8 GB max heap, but the earlier runs of this workload peaked at 3.3-3.7 GB RSS; 12 keeps the same declaration as native-scale-20261022.
H=$(cd "$(dirname "$0")" && pwd)
if [ "${1:-}" != "--inner" ]; then
  rm -f "$H/out/gc-split.done"; mkdir -p "$H/out"
  setsid nohup bash "$H/start_gc_split.sh" --inner > "$H/waiter.out" 2>&1 < /dev/null &
  echo "started waiter pid $!"; exit 0
fi
echo "$(date '+%F %T') waiting for chain4.sh"
while :; do
  found=0
  for f in /proc/[0-9]*/cmdline; do
    [ "$(tr '\0' ' ' < "$f" 2>/dev/null)" = "bash chain4.sh " ] && { found=1; break; }
  done
  [ $found = 0 ] && break
  sleep 30
done
echo "$(date '+%F %T') chain4.sh gone, starting job"
NEED_GB=12 JOB_MEM_GB=13 HEAVY_CPUS=4,5,8-15 exec bash "$H/../../tools/quiet_build.sh" bash "$H/run_gc_split.sh"
