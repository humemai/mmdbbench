#!/usr/bin/env bash
# the whole #10656 pipeline, to run behind tools/quiet_build.sh (NEED_GB=6 JOB_MEM_GB=8 HEAVY_CPUS=8-15): tests on JDK 21 and 25, bytes on main and the branch, PR if all green.
N=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/perf-10656-varint-20261026; L=$N/logs
bash $N/test_job.sh "21 25"
bash $N/run_job.sh
bash $N/finish.sh
echo "driver finished $(date -Is)" > $L/driver.done
