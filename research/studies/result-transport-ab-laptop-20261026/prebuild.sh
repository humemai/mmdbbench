#!/usr/bin/env bash
# REMOVE WHEN: the result-transport-ab-laptop study is finished. prebuild.sh: builds the four FULL templates (1,000,000 documents each, untimed, cores 14,15) and checks both wheels, so that the queue's first start (run_ab.sh -> prep.sh) finds them and builds nothing. Start it ONLY through quiet_build:
#   NEED_GB=8 JOB_MEM_GB=10 HEAVY_CPUS=14,15 bash ../../tools/quiet_build.sh ./prebuild.sh      (native heap -Xmx5g = 50% of the 10 GB scope; the data do not depend on it)
H=$(cd "$(dirname "$0")" && pwd); export RT_ISOLATE_ARGS=-Xmx5g BUILD_CPUS=14,15
exec bash "$H/prep.sh"
