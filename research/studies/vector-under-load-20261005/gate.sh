#!/usr/bin/env bash
# gate.sh CAP_GIB: returns when MemAvailable - cap >= 8 GiB AND MemAvailable - (sum over running containers of cap - current)
# - cap >= 4 GiB (HUNT-PLAN memory section and the 2026-10-05 brief). Re-checks every 60 s. Run it OUTSIDE any run timeout.
CAPKB=$(( ${1:-4} * 1024 * 1024 ))
headroom_kb() { local tot=0 id cap use
  for id in $(docker ps -q); do cap=$(docker inspect -f '{{.HostConfig.Memory}}' $id); [ "$cap" -gt 0 ] 2>/dev/null || continue
    use=$(cat /sys/fs/cgroup/system.slice/docker-$(docker inspect -f '{{.Id}}' $id).scope/memory.current 2>/dev/null || echo $cap)
    tot=$(( tot + (cap - use) / 1024 )); done; echo $tot; }
while :; do
  AV=$(awk '/^MemAvailable/{print $2}' /proc/meminfo); HR=$(headroom_kb)
  if [ $(( AV - CAPKB )) -ge $(( 8 * 1024 * 1024 )) ] && [ $(( AV - HR - CAPKB )) -ge $(( 4 * 1024 * 1024 )) ]; then
    echo "# $(date -u +%TZ) gate open: MemAvailable $((AV/1024)) MiB, running-container headroom $((HR/1024)) MiB"; exit 0; fi
  echo "# $(date -u +%TZ) gate closed: MemAvailable $((AV/1024)) MiB, running-container headroom $((HR/1024)) MiB"; sleep 60
done
