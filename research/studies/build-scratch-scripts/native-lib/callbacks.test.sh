#!/usr/bin/env bash
# waits for the callbacks native-image build, then runs the callback tests and a regression subset against it
until [ -e $BUILD_SCRATCH/native-lib/callbacks.done ]; do sleep 20; done
OUT=$BUILD_SCRATCH/native-lib/callbacks-test; mkdir -p $OUT; : > $OUT/summary.txt
if ! grep -q "rc=0" $BUILD_SCRATCH/native-lib/callbacks.done || [ ! -e $BUILD_SCRATCH/native-lib/callbacks/libarcadedb.so ]; then
  echo "BUILD FAILED: see $BUILD_SCRATCH/native-lib/callbacks.quiet.out and callbacks/build.log" > $OUT/summary.txt; touch $OUT/done; exit 1
fi
cd $BUILD_SCRATCH/wt-ap-callbacks
export ARCADEDB_BACKEND=native ARCADEDB_NATIVE_LIB=$BUILD_SCRATCH/native-lib/callbacks/libarcadedb.so PYTHONPATH=$BUILD_SCRATCH/wt-ap-callbacks/src
for f in test_python_callbacks test_python_function_interrupt test_native_udf test_async_executor test_sigint test_interrupt_hygiene test_transaction_context_interrupt test_results_after_close test_core test_cypher test_resultset test_concurrency test_percall_calls test_native_startup_runtime; do
  timeout 900 taskset -c 8-11 uv run --python 3.12 --no-project --with pytest --with numpy --with pandas --with pyarrow --with requests --with jpype1 python -X faulthandler -m pytest -p no:cacheprovider -q -rfEs tests/$f.py > $OUT/$f.log 2>&1
  echo "$f rc=$? $(tail -1 $OUT/$f.log)" >> $OUT/summary.txt
done
touch $OUT/done
