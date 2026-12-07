#!/usr/bin/env bash
# REMOVE WHEN: the v2 rerun (RERUN-v2.md) is reported or dropped.
# find-pids-v2.sh: READ-ONLY. Prints the ids STOP-AND-SWAP.md needs: RUNNER=<pid> (the laptop night queue runner: bash <queue dir>/night_queue.sh), JOB=<pid> (leader of the study job's process group:
# bash ./run_ab.sh or ./run_ab_v2.sh with cwd = this folder; its pid is its group id, the runner's TERM trap kills that group), CONTAINER=<name> (odp-* server containers). /proc only, never pgrep or pkill
# (they match the shell that runs them); own pid and parent pid skipped. Same test as alive_script() of night_queue.sh. No output = nothing of the kind is running.
set -u
H=$(cd "$(dirname "$0")" && pwd); Q=$(cd "$H/../laptop-night-queue-20261022" && pwd)
for d in /proc/[0-9]*; do
  p=${d#/proc/}; [ "$p" = "$$" ] && continue; [ "$p" = "$PPID" ] && continue
  mapfile -d '' a < "$d/cmdline" 2> /dev/null || continue
  [ "${#a[@]}" -ge 2 ] || continue
  case "${a[0]##*/}" in bash|sh|zsh|dash) ;; *) continue;; esac
  s=${a[1]}; case $s in /*) ;; *) c=$(readlink "$d/cwd" 2> /dev/null) || continue; s=$c/${s#./};; esac
  if [ "$s" = "$Q/night_queue.sh" ]; then echo "RUNNER=$p"
  elif [ "$s" = "$H/run_ab.sh" ] || [ "$s" = "$H/run_ab_v2.sh" ]; then
    rest=$(sed 's/^.*) //' "$d/stat" 2> /dev/null) || continue; read -r _st _pp pg _sid _ <<< "$rest"
    [ "$pg" = "$p" ] && echo "JOB=$p ($(basename "$s"))"
  fi
done
command -v docker > /dev/null 2>&1 && docker ps --format '{{.Names}}' 2> /dev/null | grep '^odp-' | sed 's/^/CONTAINER=/'
exit 0
