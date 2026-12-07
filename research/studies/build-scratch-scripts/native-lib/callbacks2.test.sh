#!/usr/bin/env bash
# 1) test_cypher exists_type on the BASE (origin/native-two-dist source + the two-dist image); 2) after the callbacks2 build: the callback tests on the new image
OUT=$BUILD_SCRATCH/native-lib/callbacks2-test; mkdir -p $OUT; : > $OUT/summary.txt
RUN="uv run --python 3.12 --no-project --with pytest --with numpy --with pandas --with pyarrow --with requests --with jpype1 python -X faulthandler -m pytest -p no:cacheprovider -q -rfEs"
B=$BUILD_SCRATCH/wt-ap-base-check
[ -d $B ] || git -C $REPOS/humemai/arcadedb-python worktree add -q --detach $B origin/native-two-dist
( cd $B && ARCADEDB_BACKEND=native ARCADEDB_NATIVE_LIB=$BUILD_SCRATCH/native-lib/two-dist/libarcadedb.so PYTHONPATH=$B/src taskset -c 8-11 $RUN tests/test_cypher.py > $OUT/base_test_cypher.log 2>&1; echo "BASE test_cypher (origin/native-two-dist source + two-dist image) rc=$? $(tail -1 $OUT/base_test_cypher.log)" >> $OUT/summary.txt )
until [ -e $BUILD_SCRATCH/native-lib/callbacks2.done ]; do sleep 20; done
if ! grep -q "rc=0" $BUILD_SCRATCH/native-lib/callbacks2.done || [ ! -e $BUILD_SCRATCH/native-lib/callbacks2/libarcadedb.so ]; then
  echo "BUILD FAILED: see $BUILD_SCRATCH/native-lib/callbacks2.quiet.out and callbacks2/build.log" >> $OUT/summary.txt; touch $OUT/done; exit 1
fi
cd $BUILD_SCRATCH/wt-ap-callbacks
export ARCADEDB_BACKEND=native ARCADEDB_NATIVE_LIB=$BUILD_SCRATCH/native-lib/callbacks2/libarcadedb.so PYTHONPATH=$BUILD_SCRATCH/wt-ap-callbacks/src
for f in test_python_callbacks test_python_function_interrupt test_native_udf test_async_executor test_sigint test_interrupt_hygiene test_transaction_context_interrupt test_results_after_close test_core test_cypher test_resultset test_concurrency test_percall_calls test_native_startup_runtime; do
  timeout 900 taskset -c 8-11 $RUN tests/$f.py > $OUT/$f.log 2>&1
  echo "$f rc=$? $(tail -1 $OUT/$f.log)" >> $OUT/summary.txt
done
touch $OUT/done
