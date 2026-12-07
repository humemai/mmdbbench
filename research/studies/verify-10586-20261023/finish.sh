#!/usr/bin/env bash
# REMOVE WHEN: see vm_job.sh. Waits for logs/done, then writes SCORE.md and comment-10586.md (score.py) into logs/finish.out.
cd "$(dirname "$0")"; while [ ! -f logs/done ]; do sleep 30; done; python3 -I score.py > logs/finish.out 2>&1; touch logs/scored
