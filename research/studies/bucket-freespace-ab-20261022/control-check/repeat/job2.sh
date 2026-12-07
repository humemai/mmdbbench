#!/usr/bin/env bash
# REMOVE WHEN: the bucket-freespace-ab study is finished. UNTIMED per-chunk placement diagnostic. Run via quiet_build.sh. stderr is NOT filtered.
set -u; C=$(cd "$(dirname "$0")" && pwd); export H=$C/../../; . "$H/env.sh"; export UV_OFFLINE=1
for arm in A B M; do
  for spec in "0.2:" "0.1:0.3" "0.1:" "0.3:"; do
    fr=${spec%%:*}; pre=${spec##*:}
    echo "== arm $arm frac $fr pre ${pre:--} $(date -Is)"; cd "$H" && PRE=$pre run_arm "$arm" "$C/diag.py" "$arm" "$fr" 2>&1; echo "== exit $?"
  done
done
echo "JOB DONE $(date -Is)"
