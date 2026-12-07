#!/usr/bin/env bash
# Detached job body (through quiet_build.sh): SIFT (first N rows of sift_train, EUCLIDEAN, 300 sift_test queries + 300 stored-vector probes):
# default index at 10k/100k (3 reps), then the `big` variant (maxConnections 64, beamWidth 200) at 10k/100k (1 rep).
set -u
cd "$(dirname "$0")"
echo "job start $(date -Is) cpus=$(taskset -pc $$) cgroup=$(cat /sys/fs/cgroup/$(cut -d: -f3 /proc/self/cgroup)/memory.max 2>&1)"
/usr/bin/python3 run.py --dataset sift --scales 10000,100000 --variants default --reps 3; r1=$?
/usr/bin/python3 run.py --dataset sift --scales 10000,100000 --variants big --reps 1; r2=$?
echo "ALLDONE-SIFT rc1=$r1 rc2=$r2"; exit $(( r1 | r2 ))
