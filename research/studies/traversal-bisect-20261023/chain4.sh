#!/usr/bin/env bash
# REMOVE WHEN: the traversecost regression of mini stage qMA04 is bisected, filed (or ruled out) and verified (README in this folder).
# chain4.sh: current main against current main + the probe prototype (p4, JDK 25 then 21), then p5 (6c6d05d406 against current main, JDK 25).
# In order: library of 1e0507a522 (waits for the build job already queued, or builds), library of the fix, the tests on the fix (result in logs-fixtests, does not stop the chain: the timing is independent), then run_ab.sh for p4 25, p4 21, p5 25.
# Resumable: the same command again. Result lines in chain4.log. Never edit in place.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"; TOOLS=$H/../../tools; LOG=$H/chain4.log; FIX=1a84be32b3
say() { echo "$(date '+%F %T') $*" | tee -a "$LOG"; }
ensure() { local s=$1; libdir "$s" > /dev/null && return 0; say "build $s (quiet_build, NEED_GB=7)"; NEED_GB=7 JOB_MEM_GB=8 bash "$TOOLS/quiet_build.sh" bash "$H/build.sh" "$s" 2>&1 | tail -3 | tee -a "$LOG"; libdir "$s" > /dev/null || { say "build of $s failed"; exit 1; }; }
# the queued build job of 1e0507a522 (started by hand) may still run: wait for its library, at most 40 min
for i in $(seq 1 240); do libdir 1e0507a522 > /dev/null && break; pgrep -f "[b]uild.sh 1e0507a522" > /dev/null || break; sleep 10; done
ensure 1e0507a522; ensure "$FIX"
say "tests on $FIX (quiet_build, NEED_GB=9)"; NEED_GB=9 JOB_MEM_GB=10 bash "$TOOLS/quiet_build.sh" bash "$H/fixtests.sh" "$FIX" > "$H/fixtests-$FIX.out" 2>&1; say "tests rc=$?: $(tr '\n' ' ' < "$H/logs-fixtests/$FIX.summary" 2>/dev/null | cut -c1-300)"
for pj in "p4 25" "p4 21" "p5 25"; do set -- $pj; bash "$H/run_ab.sh" "$1" "$2" > "$H/run-$1-jdk$2.log" 2>&1; rc=$?; say "$(bash "$H/verdict.sh" "$1" "$2" 2>&1) (run_ab rc=$rc)"; [ $rc = 0 ] || [ $rc = 75 ] || exit $rc; [ $rc = 75 ] && exit 75; done
say "chain4 done"
