#!/usr/bin/env bash
# AFTER arms on the instrumented image (bulk copy vs the old byte loop, switched at run time), interleaved, 2 rounds. Always inside quiet_build:
#   HEAVY_CPUS=8-15 NEED_GB=5 JOB_MEM_GB=8 bash ../../tools/quiet_build.sh bash run_after.sh        (marker AFTER_DONE)
cd "$(dirname "$0")"; PY=$HOME/repos/humemai/arcadedb-embedded-python/.venv/bin/python
export ARCADEDB_NATIVE_ISOLATE_ARGS="-Xmx4g" NAT=$HOME/build-scratch/native-columnar-ab/x/B ARCADEDB_NATIVE_LIB=$HOME/build-scratch/native-lib/nresult/libarcadedb.so
for r in r1 r2; do
  taskset -c 10 $PY probe.py out/after_bulk_$r.json $HOME/build-scratch/native-result-db/bulk_$r > out/after_bulk_$r.log 2>&1
  ARCADEDB_NATIVE_OUT_LOOP=1 taskset -c 10 $PY probe.py out/after_loop_$r.json $HOME/build-scratch/native-result-db/loop_$r > out/after_loop_$r.log 2>&1
done
# digests of the unmodified wheel (old image, old loop), small iteration counts: must equal the instrumented image's digests
env -u ARCADEDB_NATIVE_LIB SCALE=0.05 taskset -c 10 $PY probe.py out/before_digest.json $HOME/build-scratch/native-result-db/bdig > out/before_digest.log 2>&1
touch AFTER_DONE
