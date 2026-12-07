#!/usr/bin/env bash
# REMOVE WHEN: the bucket-freespace-ab study is finished. UNTIMED: does the throttled free-space gather explain the old-page capacity? stderr NOT filtered.
set -u; C=$(cd "$(dirname "$0")" && pwd); export H=$C/../../; . "$H/env.sh"; export UV_OFFLINE=1
for arm in A M; do
  for spec in "none:" "sleep:6" "scan:1"; do
    kind=${spec%%:*}; v=${spec##*:}
    echo "== arm $arm $kind $v $(date -Is)"; cd "$H"
    ( export PRE=; case $kind in sleep) export SLEEP=$v;; scan) export SCAN=1;; esac; run_arm "$arm" "$C/diag.py" "$arm" 0.3 ) 2>&1; echo "== exit $?"
  done
done
echo "JOB DONE $(date -Is)"
