#!/usr/bin/env bash
# Detached job body (through quiet_build.sh): default index at 10k/50k/100k (3 reps), then the build-knob variants at 100k (1 rep).
set -u
cd "$(dirname "$0")"
echo "job start $(date -Is) cpus=$(taskset -pc $$) cgroup=$(cat /sys/fs/cgroup/$(cut -d: -f3 /proc/self/cgroup)/memory.max 2>&1)"
/usr/bin/python3 run.py --scales 10000,50000,100000 --variants default --reps 3 --skip-done; r1=$?
/usr/bin/python3 run.py --scales 100000 --variants hier,big,efmeta,afterload --reps 1 --skip-done; r2=$?
echo "ALLDONE rc1=$r1 rc2=$r2"; exit $(( r1 | r2 ))
