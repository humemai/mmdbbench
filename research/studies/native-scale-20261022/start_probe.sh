#!/usr/bin/env bash
# start_probe.sh: launch the whole probe detached, through quiet_build (NEED_GB=12: 8 GB heap + off-heap + the Python process). Writes native-scale-probe.done at the end.
H=$(cd "$(dirname "$0")" && pwd); rm -f "$H/native-scale-probe.done"
NEED_GB=12 JOB_MEM_GB=13 setsid nohup bash "$H/../../tools/quiet_build.sh" bash "$H/run_probe.sh" > "$H/probe.out" 2>&1 < /dev/null &
echo "started pid $!"
