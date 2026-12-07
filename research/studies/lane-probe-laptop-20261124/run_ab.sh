#!/usr/bin/env bash
# A harmless probe of the lane admission (2026-11-24): records which lane and which cores it ran on, burns one core for 20 s so that two
# probes at the same time show whether three compare lanes really run in parallel, and writes the evidence. Reads nothing, changes nothing.
set -euo pipefail
OUT="${OUT:?OUT is not set}"
HERE="$(cd "$(dirname "$0")" && pwd)"
O="$HERE/$OUT"
mkdir -p "$O"
{
  echo "started $(date -u +%FT%TZ)"
  echo "host $(hostname)"
  echo "lane ${HUMEM_HOST_LANE:-unset} class ${HUMEM_HOST_LANE_CLASS:-unset} cell_class ${HUMEM_HOST_CELL_CLASS:-unset} cpus ${HUMEM_HOST_CPUS:-unset}"
  grep Cpus_allowed_list /proc/self/status
} > "$O/probe.txt"
# one busy core for 20 seconds
end=$((SECONDS + 20))
while [ "$SECONDS" -lt "$end" ]; do :; done
echo "finished $(date -u +%FT%TZ)" >> "$O/probe.txt"
cp "$O/probe.txt" "$O/analysis.txt"
