#!/usr/bin/env bash
# REMOVE WHEN: see mvn_job.sh. Waits for logs/native.done, then runs the openapi probe (quiet_build) and score.py -> SCORE.md; ends with logs/native-finish.done.
N=$(cd "$(dirname "$0")" && pwd); while [ ! -f $N/logs/native.done ]; do sleep 30; done
NEED_GB=4 JOB_MEM_GB=5 HEAVY_CPUS=8-11 bash $N/../../tools/quiet_build.sh bash $N/probe.sh openapi > $N/logs/probe-openapi.out 2>&1
python3 -I $N/score.py > $N/SCORE.md 2>&1; touch $N/logs/native-finish.done
