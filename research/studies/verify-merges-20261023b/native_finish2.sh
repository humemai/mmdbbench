#!/usr/bin/env bash
# REMOVE WHEN: see mvn_job.sh. After native_finish.sh: writes comment-10630.md and comment-10624.md.
N=$(cd "$(dirname "$0")" && pwd); while [ ! -f $N/logs/native-finish.done ]; do sleep 30; done; python3 -I $N/gen_native_comments.py > $N/logs/gen-native.out 2>&1; touch $N/logs/gen-native.done
