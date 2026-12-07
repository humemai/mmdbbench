#!/usr/bin/env bash
# REMOVE WHEN: the study (README.md here) is reported or dropped.
# envcheck.sh: UNTIMED, offline, on cores 14,15 (the light-gate cores of the old release.sh; never the timed pair 6,7). For every arm of ARMS: build the arm's environment through uvrun.sh and print the ENV line of
# envcheck.py; exit 1 if any arm is not what env.sh pins. Order T X Z L X T: if a uv cache could hand one wheel's files to the other arm, the second pass of X or T would show the other's init_sha.
# run_ab_t.sh runs it before the first round; README-RUN.md says to run it by hand first.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1
rc=0
for a in T X Z L X T; do
  case " $ARMS " in *" $a "*) ;; *) continue;; esac
  taskset -c 14,15 nice -n 10 "$H/uvrun.sh" "$a" "$H/envcheck.py" "$a" "$(arm_init_sha "$a")" || { echo "envcheck: arm $a is NOT the pinned environment"; rc=1; }
done
[ $rc = 0 ] && echo "envcheck: every arm is the pinned environment"
exit $rc
