#!/usr/bin/env bash
# The one image rebuild: native-preview + commit 7f350cd034 (bulk copy) + instrumented.patch (out_timers_ns in arcadedb_n_diag, runtime switch
# ARCADEDB_NATIVE_OUT_LOOP=1 back to the old byte loop). Always inside quiet_build:
#   [XMX=8g] HEAVY_CPUS=8-15 NEED_GB=13 JOB_MEM_GB=14 bash ../../tools/quiet_build.sh bash build_instrumented.sh
cd "$HOME/build-scratch/wt-nresult" && XMX=${XMX:-12g} bash native-spike/scripts/preview-build.sh "$HOME/build-scratch/native-lib/nresult" > "$HOME/build-scratch/native-lib/nresult/qb.out" 2>&1; echo $? > "$HOME/build-scratch/native-lib/nresult/exit.code"
