#!/usr/bin/env bash
# REMOVE WHEN: see below. RETIRED 2026-10-23 (DECISIONS #209): replaced by lines in laptop-night-queue-20261022/queue.txt (the queue runs at any hour); the waiter was stopped before it started either study.
# REMOVE WHEN: the savepoint-ab-laptop and native-xms-ab-laptop studies (READMEs in their folders) are finished.
# waiter.sh: start savepoint-ab-laptop-20261023 and then native-xms-ab-laptop-20261023 only after BOTH laptop studies that were running on 2026-10-23 have ended:
#   (1) ../server-jvm-native-ab-20261022/laptop-ab/run.log ends with ALLDONE, or no process runs bash ../server-jvm-native-ab-20261022/laptop_run_ab.sh any more;
#   (2) ../driver-hotpath-laptop-20261023/run.log ends with ALLDONE, or no process runs bash run_ab.sh in the working directory ../driver-hotpath-laptop-20261023.
# Processes are found by enumerating /proc/*/cmdline and comparing the script path exactly (argv[0] a shell, argv[1] the script, relative paths resolved against the process's cwd); pgrep -f would match its own shell.
# "Process gone" must hold in two polls 60 s apart (a script that is only between two commands does not count). Poll every 60 s; no LLM turns.
# Study 2 is chain.sh: stage A (untimed, quiet_build) -> select.py -> stage B (run_ab.sh, timed).
# Both studies get the SAME deadline: DL (epoch seconds, argument 1; arm time: `date -d 'tomorrow 01:30' +%s`), so the 02:00 night queue finds the lock free. Each is run in the foreground one after the other;
# an exit code is logged and the next study starts whatever it was (75 = paused at the deadline). Log: waiter.log in this folder.
# Usage (arm): DL=$(date -d 'tomorrow 01:30' +%s); setsid nohup bash waiter.sh "$DL" > waiter.out 2>&1 < /dev/null &
set -u
H=$(cd "$(dirname "$0")" && pwd); R=$(cd "$H/.." && pwd); DL=${1:?deadline epoch seconds}; LOG=$H/waiter.log
log() { echo "$(date '+%F %T') $*" >> "$LOG"; }
alive_script() { # alive_script ABS_SCRIPT_PATH: 0 when some process runs "<shell> <that path>" (path absolute, or relative to the process's cwd)
  local p a s c; for p in /proc/[0-9]*; do [ -r "$p/cmdline" ] || continue; mapfile -d '' a < "$p/cmdline" 2> /dev/null || continue
    [ "${#a[@]}" -ge 2 ] || continue; case "${a[0]##*/}" in bash|sh|zsh|dash) ;; *) continue;; esac
    s=${a[1]}; case $s in /*) ;; *) c=$(readlink "$p/cwd" 2> /dev/null) || continue; s=$c/${s#./};; esac
    [ "$s" = "$1" ] && return 0
  done; return 1; }
ended() { # ended LOGFILE SCRIPT: ALLDONE as the last line of the log, or the script's process gone (checked twice, 60 s apart)
  [ "$(tail -n 1 "$1" 2> /dev/null)" = ALLDONE ] && return 0
  alive_script "$2" && return 1
  sleep 60; alive_script "$2" && return 1; return 0; }
S1=$R/server-jvm-native-ab-20261022/laptop_run_ab.sh; L1=$R/server-jvm-native-ab-20261022/laptop-ab/run.log
S2=$R/driver-hotpath-laptop-20261023/run_ab.sh; L2=$R/driver-hotpath-laptop-20261023/run.log
log "waiter pid $$ armed; deadline $(date -d @"$DL" '+%F %T') ($DL); waiting for $S1 and $S2"
while :; do
  a=0; b=0; ended "$L1" "$S1" && a=1; ended "$L2" "$S2" && b=1
  [ "$a$b" = 11 ] && break
  [ "$(date +%s)" -ge "$DL" ] && { log "deadline passed before both studies ended (server-jvm ended=$a, driver-hotpath ended=$b): not starting"; exit 0; }
  sleep 60
done
log "both studies ended: starting savepoint-ab-laptop-20261023"
export NIGHT_DEADLINE=$DL
( cd "$R/savepoint-ab-laptop-20261023" && ./run_ab.sh >> run.log 2>&1 ); log "savepoint-ab-laptop-20261023 exit $?"
log "starting native-xms-ab-laptop-20261023 (chain.sh: stage A untimed, select.py, stage B timed)"
( cd "$R/native-xms-ab-laptop-20261023" && ./chain.sh >> run.log 2>&1 ); log "native-xms-ab-laptop-20261023 exit $?"
log "waiter done"
