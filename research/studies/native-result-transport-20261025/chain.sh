#!/usr/bin/env bash
# waits for the instrumented image, then runs the AFTER arms through quiet_build and writes the tables (marker CHAIN_DONE)
cd "$(dirname "$0")"
until [ -e "$HOME/build-scratch/native-lib/nresult/exit.code" ]; do sleep 15; done
if [ "$(cat "$HOME/build-scratch/native-lib/nresult/exit.code")" = 0 ]; then
  HEAVY_CPUS=8-15 NEED_GB=3 JOB_MEM_GB=5 bash ../../tools/quiet_build.sh bash run_after.sh > out/after_wrapper.log 2>&1
  python3 make_table.py > out/tables.md 2> out/tables.err
fi
touch CHAIN_DONE
