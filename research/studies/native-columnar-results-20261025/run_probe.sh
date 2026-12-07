#!/usr/bin/env bash
# second run of the probe stage (the first run of run_ncol.sh stopped at a leftover os.environ["NAT"] in probe_col.py, after the tests and the digests had passed).
# Digests again (record ids compared as text), the untimed probe on three arms, tables. Through quiet_build:
#   HEAVY_CPUS=8-15 NEED_GB=5 JOB_MEM_GB=7 bash ../../tools/quiet_build.sh bash run_probe.sh    (marker PROBE_DONE)
cd "$(dirname "$0")"; W=$HOME/build-scratch/wt-ncolres; PY=$HOME/repos/humemai/arcadedb-embedded-python/.venv/bin/python; LIB=$HOME/build-scratch/native-lib/ncol/libarcadedb.so
S=$HOME/build-scratch/native-columnar-results; DB=$S/db2; rm -rf "$DB"; mkdir -p "$DB" out; rm -f PROBE_DONE
export ARCADEDB_NATIVE_ISOLATE_ARGS="-Xmx4g" ARCADEDB_BACKEND=native ARCADEDB_NATIVE_LIB=$LIB SRC=$W/bindings/python/src TESTS=$W/bindings/python/tests/test_native_columnar_results.py
JV=$HOME/build-scratch/native-json-transport/jvm-main; [ -d $JV/arcadedb_embedded ] || JV=$HOME/build-scratch/native-json-transport/jvm-branch
BACKEND=native taskset -c 10 $PY digest_mixed.py out/dig_native.json $DB/d1 > out/dig_native.log 2>&1
( unset ARCADEDB_BACKEND ARCADEDB_NATIVE_LIB; BACKEND=jvm SRC=$JV taskset -c 10 $PY digest_mixed.py out/dig_jvm.json $DB/d2 > out/dig_jvm.log 2>&1 )
for r in r1 r2; do
  taskset -c 10 env ARCADEDB_NATIVE_COLRES=0 $PY probe_col.py out/col_off_$r.json $DB/off_$r > out/col_off_$r.log 2>&1
  taskset -c 10 $PY probe_col.py out/col_on_$r.json $DB/on_$r > out/col_on_$r.log 2>&1
  taskset -c 10 env ARCADEDB_NATIVE_COLRES_MIN=1 $PY probe_col.py out/col_on1_$r.json $DB/on1_$r > out/col_on1_$r.log 2>&1
done
python3 make_table.py > out/tables.md 2> out/tables.err
touch PROBE_DONE
