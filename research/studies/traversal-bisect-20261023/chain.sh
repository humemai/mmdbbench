#!/usr/bin/env bash
# REMOVE WHEN: the traversecost regression of mini stage qMA04 is bisected, filed and verified.
# chain.sh [PAIR...]  (default: p1 p0 p3 p2): the whole bisect, resumable (rerun the same command after a pause: finished runs and libraries are kept). For each pair, in order:
#   1. ensure both libraries exist (a missing one = ONE tools/quiet_build.sh job: NEED_GB=7 JOB_MEM_GB=8 bash build.sh SHA, one build per job, sequential);
#   2. run_ab.sh PAIR 25, then PAIR 21 (a verdict UNCLEAR is rerun once into OUT=ab2);
#   3. verdict.sh: PRESENT on either JDK stops the chain (the pair holds the regression: next step is the commits inside it); otherwise the next pair.
# So p1 (parent against 107b1b2783) first; only when p1 is flat do p0 (the four commits around it, no build), p3 (26.10.2 against 6d7e4400a3, no build), then p2 (35e6b44ed2 pair, two builds).
# Result lines go to chain.log (also on stdout). A pair whose run exits 75 (deadline) or 1 stops the chain with that code.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"; TOOLS=$H/../../tools; LOG=$H/chain.log
say() { echo "$(date '+%F %T') $*" | tee -a "$LOG"; }
ensure() { local s; for s in "$@"; do libdir "$s" > /dev/null && continue; say "build $s (quiet_build, NEED_GB=7)"; NEED_GB=7 JOB_MEM_GB=8 bash "$TOOLS/quiet_build.sh" bash "$H/build.sh" "$s" 2>&1 | tail -3 | tee -a "$LOG"; libdir "$s" > /dev/null || { say "build of $s failed"; exit 1; }; done; }
settle() { local p=$1 j=$2 rc v; bash "$H/run_ab.sh" "$p" "$j" > "$H/run-$p-jdk$j.log" 2>&1; rc=$?; [ $rc = 0 ] || { say "$p jdk$j run_ab.sh rc=$rc (see run-$p-jdk$j.log)"; exit $rc; }
  v=$(bash "$H/verdict.sh" "$p" "$j"); rc=$?; say "$v"
  if [ $rc = 11 ] || [ $rc = 12 ]; then OUT=$H/ab/$p-jdk$j-ab2 bash "$H/run_ab.sh" "$p" "$j" > "$H/run-$p-jdk$j-ab2.log" 2>&1 || { say "$p jdk$j ab2 rc=$?"; exit 1; }
    v=$(bash "$H/verdict.sh" "$p" "$j" "$H/ab/$p-jdk$j-ab2"); rc=$?; say "ab2: $v"; fi
  return $rc; }
PAIRS=("$@"); [ ${#PAIRS[@]} = 0 ] && PAIRS=(p1 p0 p3 p2)
for p in "${PAIRS[@]}"; do
  set -- $(pair_shas "$p"); [ -n "${2:-}" ] || { say "unknown pair $p"; exit 2; }
  ensure "$1" "$2"
  present=0; for j in 25 21; do settle "$p" "$j"; [ $? = 0 ] && present=1; done
  [ $present = 1 ] && { say "RESULT: pair $p holds the slowdown (PRESENT on at least one JDK): A $1 B $2. Next: bisect inside it."; exit 0; }
  say "pair $p: no PRESENT verdict on JDK 25 or 21, next pair"
done
say "RESULT: no pair showed it (all FLAT or UNCLEAR): see ab/*/ab-verdicts.log"; exit 0
