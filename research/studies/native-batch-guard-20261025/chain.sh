#!/usr/bin/env bash
# REMOVE WHEN: the PR from fix/native-graph-batch-guard-and-vertex-parallel (P-04, P-01b) is merged and the nbatch image is no longer needed.
# build the image ONCE into a NEW folder (never reuse or delete another study's folder), then run the tests on it.
# Markers: BATCH_DONE (always, last), BATCH_FAILED (build failed, or a test file failed). Results: out/pytest_*.log, out/pytest_exit.log.
H=$(cd "$(dirname "$0")" && pwd); cd "$H"; mkdir -p out; rm -f "$H/BATCH_DONE" "$H/BATCH_FAILED" "$H/out/pytest_exit.log"
WT=$HOME/build-scratch/wt-nbatch; O=$HOME/build-scratch/native-lib/nbatch; Q=$H/../../tools/quiet_build.sh
[ -e "$O" ] && { echo "$O exists: never reuse an image folder" > "$H/out/build_wrapper.log"; touch "$H/BATCH_FAILED" "$H/BATCH_DONE"; exit 1; }
XMX=8g HEAVY_CPUS=8-15 NEED_GB=10 JOB_MEM_GB=11 bash "$Q" bash build_nbatch.sh > "$H/out/build_wrapper.log" 2>&1
[ "$(cat "$O/exit.code" 2>/dev/null)" = 0 ] || { touch "$H/BATCH_FAILED" "$H/BATCH_DONE"; exit 1; }
cd "$WT/bindings/python" || { touch "$H/BATCH_FAILED" "$H/BATCH_DONE"; exit 1; }
# T NAME LIB ARGS...: one pytest run on the native backend over the library LIB, log out/pytest_NAME.log, exit code appended to out/pytest_exit.log
T() { local n=$1 lib=$2; shift 2
  env -u PYTHONPATH PYTHONPATH=$WT/bindings/python/src ARCADEDB_BACKEND=native ARCADEDB_NATIVE_LIB=$lib ARCADEDB_NATIVE_ISOLATE_ARGS=-Xmx2g \
    uv run --no-project --offline --python 3.12 --with numpy==2.5.4 --with jpype1==1.7.1 --with pandas --with pyarrow --with pytest --with pytest-timeout \
    python -m pytest -p no:cacheprovider --timeout=900 -rfEsxX "$@" > "$H/out/pytest_$n.log" 2>&1
  echo "$n exit $?" >> "$H/out/pytest_exit.log"; }
export -f T 2>/dev/null; export WT H
Q2="HEAVY_CPUS=8-15 NEED_GB=3 JOB_MEM_GB=5"
run() { env $Q2 bash "$Q" bash -c "$(declare -f T); WT=$WT H=$H; T \"\$@\"" _ "$@" > /dev/null 2>&1; }
# the new image: the P-04 tests, the vertex-type class, then the files #535 touched plus the bulk-load files
run focus $O/libarcadedb.so tests/test_graph_batch.py::test_a_second_graph_batch_is_refused_while_one_is_open tests/test_graph_batch.py::test_two_concurrent_batches_on_one_hub_lose_no_edge tests/test_graph_batch.py::test_graph_batch_close_refused_in_the_callers_transaction_can_be_retried tests/test_bulk_insert.py::TestInsertManyVertexType
run files $O/libarcadedb.so tests/test_graph_batch.py tests/test_resultset_read_errors.py tests/test_sparse_quantization_compact.py tests/test_vector_sql.py tests/test_bulk_insert.py tests/test_insert_columns.py tests/test_async_executor.py
grep -E "^(focus|files) exit [^0]" "$H/out/pytest_exit.log" > /dev/null && touch "$H/BATCH_FAILED"
touch "$H/BATCH_DONE"
