#!/usr/bin/env bash
# the new test file and the #520/#521 transport tests on the new image, COLRES=1 and 0. Through quiet_build: HEAVY_CPUS=8-15 NEED_GB=3 JOB_MEM_GB=5 bash ../../tools/quiet_build.sh bash run_pytest.sh
cd "$(dirname "$0")"; mkdir -p out; R=$PWD; W=$HOME/build-scratch/wt-ncolres; PY=$HOME/repos/humemai/arcadedb-embedded-python/.venv/bin/python; : > out/pytest_exit.log; rc=0
cd $W/bindings/python && for m in 1 0; do
  ARCADEDB_BACKEND=native ARCADEDB_NATIVE_LIB=$HOME/build-scratch/native-lib/ncol/libarcadedb.so ARCADEDB_NATIVE_ISOLATE_ARGS=-Xmx4g ARCADEDB_NATIVE_COLRES=$m PYTHONPATH=src taskset -c 10 $PY -m pytest tests/test_native_columnar_results.py tests/test_native_result_transport.py -q -p no:cacheprovider > $R/out/pytest_colres$m.log 2>&1; e=$?; echo "colres=$m exit $e" >> $R/out/pytest_exit.log; [ $e = 0 ] || rc=1
done; exit $rc
