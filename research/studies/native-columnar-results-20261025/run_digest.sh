#!/usr/bin/env bash
# digests only (native modes vs the JVM wheel) and the tables again, from the probe runs already on disk. Through quiet_build: HEAVY_CPUS=8-15 NEED_GB=4 JOB_MEM_GB=6 bash ../../tools/quiet_build.sh bash run_digest.sh
cd "$(dirname "$0")"; W=$HOME/build-scratch/wt-ncolres; PY=$HOME/repos/humemai/arcadedb-embedded-python/.venv/bin/python; DB=$HOME/build-scratch/native-columnar-results/db4; rm -rf $DB; mkdir -p $DB
export ARCADEDB_NATIVE_ISOLATE_ARGS=-Xmx4g TESTS=$W/bindings/python/tests/test_native_columnar_results.py
ARCADEDB_BACKEND=native ARCADEDB_NATIVE_LIB=$HOME/build-scratch/native-lib/ncol/libarcadedb.so BACKEND=native SRC=$W/bindings/python/src taskset -c 10 $PY digest_mixed.py out/dig_native.json $DB/a > out/dig_native.log 2>&1
JV=$HOME/build-scratch/native-json-transport/jvm-main; BACKEND=jvm SRC=$JV taskset -c 10 $PY digest_mixed.py out/dig_jvm.json $DB/b > out/dig_jvm.log 2>&1
python3 make_table.py > out/tables.md 2> out/tables.err; touch DIGEST_DONE
