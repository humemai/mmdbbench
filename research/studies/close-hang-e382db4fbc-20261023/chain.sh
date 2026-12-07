#!/usr/bin/env bash
# REMOVE WHEN: see loop_job.sh. Runs part A (Issue6125 class alone, 20 rounds, JDK 21 then 25), then part B (whole engine set in one JVM, 8 rounds, JDK 21), one after the other (they share build dirs).
D=$(cd "$(dirname "$0")" && pwd)
bash $D/loop_job.sh 20 21 25
bash $D/loop_job_pkg.sh 8 21
touch $D/CHAIN-DONE
