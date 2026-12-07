#!/usr/bin/env bash
# memgate.sh CAP_GB: wait until MemAvailable minus CAP_GB is at least 8 GB (the laptop rule: swap is full, so a
# container is budgeted at its cap). Re-checks every minute; gives up after 3 h (exit 3) so no waiter outlives its task.
CAP=${1:-3}; DEADLINE=$(( $(date +%s) + 3*3600 ))
while :; do
  AV=$(awk '/^MemAvailable:/ {print int($2/1024)}' /proc/meminfo)
  LEFT=$(( AV - CAP*1024 ))
  [ "$LEFT" -ge 8192 ] && exit 0
  [ "$(date +%s)" -ge "$DEADLINE" ] && { echo "memgate: gave up after 3 h (MemAvailable ${AV} MB)" >&2; exit 3; }
  echo "memgate: MemAvailable ${AV} MB, minus ${CAP} GB leaves ${LEFT} MB < 8192; waiting 60 s ($(date -u +%H:%M:%SZ))" >&2
  sleep 60
done
