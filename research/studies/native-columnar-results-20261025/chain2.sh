#!/usr/bin/env bash
# second chain (after the meta-column bitmap fix): image build (the one rebuild) -> pytest -> run_probe.sh (digests, probe, tables). Markers CHAIN5_DONE, CHAIN5_FAILED.
cd "$(dirname "$0")"; mkdir -p out; Q=../../tools/quiet_build.sh; fail() { touch CHAIN5_FAILED CHAIN5_DONE; exit 1; }
rm -f CHAIN5_FAILED CHAIN5_DONE PROBE_DONE
XMX=8g HEAVY_CPUS=8-15 NEED_GB=10 JOB_MEM_GB=11 bash $Q bash build_ncol.sh > out/build_wrapper2.log 2>&1
[ "$(cat $HOME/build-scratch/native-lib/ncol/exit.code 2>/dev/null)" = 0 ] || fail
HEAVY_CPUS=8-15 NEED_GB=3 JOB_MEM_GB=5 bash $Q bash run_pytest.sh > out/run_pytest_wrapper.log 2>&1 || fail
HEAVY_CPUS=8-15 NEED_GB=5 JOB_MEM_GB=7 bash $Q bash run_probe.sh > out/run_probe_wrapper.log 2>&1
[ -e PROBE_DONE ] || fail
touch CHAIN5_DONE
