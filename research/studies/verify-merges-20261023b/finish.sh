#!/usr/bin/env bash
# REMOVE WHEN: see mvn_job.sh. Waits for logs/all.done (chain.sh) and logs/native.done, then writes SCORE.md and logs/finish.done.
N=$(cd "$(dirname "$0")" && pwd); while [ ! -f $N/logs/all.done ] || [ ! -f $N/logs/native.done ]; do sleep 30; done
python3 -I $N/score.py > $N/SCORE.md 2>&1; touch $N/logs/finish.done
