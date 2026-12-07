#!/usr/bin/env bash
# REMOVE WHEN: the footprint numbers are in the bindings docs and the disk-overhead issue is filed or dropped (see README).
# Detached job body (run through quiet_build.sh): the whole study. Args are passed to run.py.
set -u
cd "$(dirname "$0")"
echo "job start $(date -Is) cgroup=$(cat /sys/fs/cgroup/$(cut -d: -f3 /proc/self/cgroup)/memory.max 2>&1) cpus=$(taskset -pc $$)"
exec /usr/bin/python3 run.py "$@"
