#!/usr/bin/env bash
# REMOVE WHEN: the bucket-freespace-ab study is finished. job.sh: UNTIMED placement check of the reinsert_tiny control, both arms, one after the other. Run via quiet_build.sh (see README.md here).
set -u; C=$(cd "$(dirname "$0")" && pwd); export H=$C/.. ; . "$H/env.sh"; export UV_OFFLINE=1
for arm in A B; do
  echo "== arm $arm $(date -Is)"; cd "$H" && run_arm "$arm" "$C/control_check.py" "$arm" 2>&1 | grep -a -E "^CC |Traceback|Error|Exception|AssertionError|^  File"
  echo "== arm $arm exit ${PIPESTATUS[0]}"
done
echo "JOB DONE $(date -Is)"
