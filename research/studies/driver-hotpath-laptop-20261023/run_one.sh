#!/usr/bin/env bash
# REMOVE WHEN: env.sh says so. run_one.sh ARM (A = upstream main driver, B = PR branch): one fresh client process pinned to CPUS (default 6,7) against the running drvhot-arcadedb container; stdout = its RESULT line.
# Env: CPUS, GATE (1: night_gate first), REP. Exit 3 when night_gate gave up. The caller holds the timed lock (night_take) and has moved the container to the same cores.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"; . "$H/../laptop-night-queue-20261022/night_lib.sh"; ARM=$1; CPUS=${CPUS:-6,7}; GATE=${GATE:-1}
[ "$GATE" = 1 ] && { night_gate || exit 3; }
CG=/sys/fs/cgroup/system.slice/docker-$(docker inspect $NAME --format '{{.Id}}').scope/cpu.stat
if [ "$ARM" = A ]; then export DRIVER_SRC=$WT_A ROUTE=off_http; else export DRIVER_SRC=$WT_B ROUTE=off_http_branch; fi
cd "$H"; taskset -c $CPUS nice -n 0 ./uvpy.sh harness/client_run.py $ROUTE ${REP:-1} $CG --ops $OPS --calls $CALLS --warm $WARM 2>&1 | grep -a -E "^(RESULT)|^Traceback|^[A-Za-z.]*(Error|Exception)|AssertionError"
