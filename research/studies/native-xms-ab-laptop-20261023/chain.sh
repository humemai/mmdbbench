#!/usr/bin/env bash
# REMOVE WHEN: the native-xms-ab-laptop study (README in this folder) is finished.
# chain.sh: STAGE A (untimed, through quiet_build, cores 14,15) -> select.py -> STAGE B (run_ab.sh, timed). Called by ../savepoint-ab-laptop-20261023/waiter.sh after the savepoint study. Idempotent: stage A is skipped once stage-a/candidates.txt exists,
# finished stage A runs are skipped, finished stage B runs are skipped. NIGHT_DEADLINE comes from the waiter (exit 75 from run_ab.sh = paused at the deadline; the night queue resumes it: queue.txt).
set -u
H=$(cd "$(dirname "$0")" && pwd); cd "$H" || exit 1; D=$H/stage-a; mkdir -p "$D"
if [ ! -s "$D/candidates.txt" ]; then
  echo "$(date +%T) stage A start" >> "$D/run.log"
  NEED_GB=14 JOB_MEM_GB=16 HEAVY_CPUS=4,5,8-15 ../../tools/quiet_build.sh ./stage_a.sh >> "$D/run.log" 2>&1
  echo "$(date +%T) stage A end rc=$?; select.py" >> "$D/run.log"
  python3 select.py "$D" >> "$D/run.log" 2>&1
fi
exec ./run_ab.sh
