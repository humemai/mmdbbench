#!/usr/bin/env bash
# REMOVE WHEN: see vm_job.sh. Writes logs/all.done when all six jobs have ended; at 01:30 KST cancels (qb-cancel) any job that has not started, per the no-heavy-start 02:00-09:00 rule.
cd "$(dirname "$0")/logs"; JOBS="c0f96479da 990b2127b1 93a5781ed5 d8ea9ec589 98263fb1ad e382db4fbc"; cut=$(date -d 'today 01:30' +%s); [ $cut -lt $(date +%s) ] && cut=$(date -d 'tomorrow 01:30' +%s)
while :; do
  n=0; for s in $JOBS; do [ -f $s.done ] && n=$((n+1)); done; [ $n -eq 6 ] && { touch all.done; exit 0; }
  if [ $(date +%s) -ge $cut ]; then
    for s in $JOBS; do if [ ! -s $s.state ] && [ ! -f $s.done ]; then p=$(pgrep -f "[q]uiet_build.sh bash .*vm_job.sh $s"); [ -n "$p" ] && mkdir -p ~/build-scratch/qb-cancel && touch ~/build-scratch/qb-cancel/$p && echo "cancelled $s pid $p at $(date +%T)" >> watch.log && touch $s.done; fi; done
    cut=$((cut + 86400))
  fi
  sleep 60
done
