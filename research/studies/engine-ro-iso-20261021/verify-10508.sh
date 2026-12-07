#!/usr/bin/env bash
# REMOVE WHEN: PR #10508 is merged and its merge verified. RoStale on the PR head's CI jars, JDK 25 and 21, then gen_verify_10508.py.
set -u; cd "$(dirname "$0")"
S=$(../fetch-jars.sh 39563324198 2>&1 | tail -1 | grep -o "jars-[0-9a-f]*" | sed 's/jars-//'); echo "jars $S"
for J in 25 21; do ./run.sh $S $J RoStale > /dev/null 2>&1; done
python3 gen_verify_10508.py $S
