#!/usr/bin/env bash
# Baseline: the unmodified colstr wheel (query path identical to native-preview). Always inside quiet_build:
#   HEAVY_CPUS=8-15 NEED_GB=5 JOB_MEM_GB=8 bash ../../tools/quiet_build.sh bash run_before.sh
cd "$(dirname "$0")"; PY=$HOME/repos/humemai/arcadedb-embedded-python/.venv/bin/python
export ARCADEDB_NATIVE_ISOLATE_ARGS="-Xmx4g" NAT=$HOME/build-scratch/native-columnar-ab/x/B
for r in r1 r2; do taskset -c 10 $PY probe.py out/before_$r.json $HOME/build-scratch/native-result-db/before_$r > out/before_$r.log 2>&1; done
touch BEFORE_DONE
