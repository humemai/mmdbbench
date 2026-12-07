#!/usr/bin/env bash
# REMOVE WHEN: the mini resource-profile variant (MINI-PLAN.md) is deployed and moved into tools/, or dropped.
# run_cgroup_selftest_queued.sh OUTBASE: part B of test_cgroup_tools.py (live: a fake cgroup directory, then real transient systemd user scopes with MemoryMax and a busy
# loop, then the docker watcher over them) as a MEASURE-QUEUE line on cores 12,13 (target pinned to 12, sidecar and watcher on 13). No docker, no java.
# The laptop's live resource-watch service (cores 6,7, sidecar core 15) is NOT touched: the test uses other cores and other scope names.
# Queue line (not added yet, see MINI-PLAN.md section 8):
#   cgroup-sidecar-selftest | 0 | 1 | 2 | 12,13 | bash <this file> $BUILD_SCRATCH/cgroup-sidecar-selftest-1
set -u
H=$(cd "$(dirname "$0")" && pwd)
OUT=${1:?usage: run_cgroup_selftest_queued.sh OUTBASE}
mkdir -p "$OUT" || exit 70
cd /tmp || exit 70   # uv reads the working directory's config
uv run --no-project python -I "$H/test_cgroup_tools.py" --live --base "$OUT" > "$OUT/test.out" 2>&1
rc=$?
echo "run_cgroup_selftest_queued: rc=$rc, full output in $OUT/test.out"
grep -v '^ok' "$OUT/test.out" | tail -n 60
exit $rc
