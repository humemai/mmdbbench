#!/usr/bin/env bash
# Wait until MemAvailable - 3 GiB >= 8 GiB (coordinator rule, 2026-10-04); re-check every minute.
while :; do
  ma=$(awk '/MemAvailable/ {print $2}' /proc/meminfo)   # kB
  left=$(( ma - 3*1024*1024 ))
  if [ "$left" -ge $(( 8*1024*1024 )) ]; then echo "memguard ok MemAvailable_kB=$ma $(date -u +%FT%TZ)"; exit 0; fi
  echo "memguard wait MemAvailable_kB=$ma $(date -u +%FT%TZ)" >&2
  sleep 60
done
