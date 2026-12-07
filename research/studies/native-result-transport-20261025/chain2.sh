#!/usr/bin/env bash
# compile gate (already queued) -> instrumented image build (XMX=8g) -> AFTER arms -> out/tables.md. Markers: CHAIN2_DONE (always), CHAIN2_FAILED (compile or build failed).
cd "$(dirname "$0")"; G=/tmp/claude-1000/-home-tk-repos-humemai/9ddf08ad-d601-495c-934c-07d3adde9144/tasks/b9bdj81ch.output
until grep -q 'compile-rc=' "$G" 2>/dev/null; do sleep 10; done
grep -q 'compile-rc=0' "$G" || { touch CHAIN2_FAILED CHAIN2_DONE; exit 1; }
rm -f "$HOME/build-scratch/native-lib/nresult/exit.code"
XMX=8g HEAVY_CPUS=8-15 NEED_GB=10 JOB_MEM_GB=11 bash ../../tools/quiet_build.sh bash build_instrumented.sh > out/build_wrapper3.log 2>&1
[ "$(cat $HOME/build-scratch/native-lib/nresult/exit.code 2>/dev/null)" = 0 ] || { touch CHAIN2_FAILED CHAIN2_DONE; exit 1; }
HEAVY_CPUS=8-15 NEED_GB=3 JOB_MEM_GB=5 bash ../../tools/quiet_build.sh bash run_after.sh > out/after_wrapper.log 2>&1
python3 make_table.py > out/tables.md 2> out/tables.err
touch CHAIN2_DONE
