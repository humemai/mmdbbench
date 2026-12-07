#!/usr/bin/env bash
# REMOVE WHEN: the four merges of 2026-10-22 are verified (see vm_job.sh). Writes logs/all.done when every job has ended; at 01:30 KST cancels (qb-cancel) any job that has not started (no state file), per the no-heavy-start 02:00-09:00 rule.
cd "$(dirname "$0")/logs"; JOBS="3daac72647 088e2e9db8 d499b7e9c6 ee04bd202a"; cut=$(date -d 'today 01:30' +%s); [ $cut -lt $(date +%s) ] && cut=$(date -d 'tomorrow 01:30' +%s)
while :; do
  n=0; for s in $JOBS; do [ -f $s.done ] && n=$((n+1)); done; [ $n -eq 4 ] && { touch all.done; exit 0; }
  if [ $(date +%s) -ge $cut ]; then
    for s in $JOBS; do if [ ! -s $s.state ] && [ ! -f $s.done ]; then p=$(pgrep -f "[q]uiet_build.sh bash .*vm_job.sh $s"); [ -n "$p" ] && mkdir -p ~/build-scratch/qb-cancel && touch ~/build-scratch/qb-cancel/$p && echo "cancelled $s pid $p at $(date +%T)" >> watch.log && touch $s.done; fi; done
    cut=$((cut + 86400))
  fi
  sleep 60
done
