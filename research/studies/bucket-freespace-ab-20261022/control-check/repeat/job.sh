#!/usr/bin/env bash
# REMOVE WHEN: the bucket-freespace-ab study is finished. UNTIMED placement repeat: arms A (564fcc964f), B (733686c048), M (main d9faba8ca3); 3x 0.1N, then 0.05N and 0.2N once. Run via quiet_build.sh.
set -u; C=$(cd "$(dirname "$0")" && pwd); export H=$C/../../; . "$H/env.sh"; export UV_OFFLINE=1
for arm in A B M; do
  for rep in 1 2 3; do
    echo "== arm $arm rep $rep frac 0.1 $(date -Is)"; cd "$H" && FRACS=0.1 run_arm "$arm" "$C/control_check.py" "$arm" 2>&1 | grep -a -E "^CC |Traceback|Error|Exception|AssertionError|^  File"
    echo "== arm $arm rep $rep exit ${PIPESTATUS[0]}"
  done
  echo "== arm $arm fracs 0.05,0.2 $(date -Is)"; cd "$H" && FRACS=0.05,0.2 run_arm "$arm" "$C/control_check.py" "$arm" 2>&1 | grep -a -E "^CC |Traceback|Error|Exception|AssertionError|^  File"
  echo "== arm $arm fracs exit ${PIPESTATUS[0]}"
done
echo "JOB DONE $(date -Is)"
