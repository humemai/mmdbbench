#!/usr/bin/env bash
# before/after of the wide queries and the digests. Through quiet_build: HEAVY_CPUS=8-15 NEED_GB=3 JOB_MEM_GB=5 bash ../../tools/quiet_build.sh bash run_nr1.sh   (marker NR1_DONE)
cd "$(dirname "$0")"; PY=$HOME/repos/humemai/arcadedb-embedded-python/.venv/bin/python; S=$HOME/build-scratch/native-next-float-tail; DB=$S/db; mkdir -p "$DB"
X=$HOME/build-scratch/native-columnar-ab/x/B; N=$S/x/N; LIB=$HOME/build-scratch/native-lib/nnext/libarcadedb.so
export ARCADEDB_NATIVE_ISOLATE_ARGS="-Xmx4g" QUERIES=wide10k_proj,wide100k_proj
for r in r1 r2; do
  NAT=$X taskset -c 10 $PY probe.py out/nr1_before_$r.json $DB/b_$r > out/nr1_before_$r.log 2>&1
  NAT=$N ARCADEDB_NATIVE_LIB=$LIB ARCADEDB_NATIVE_NEXT_BIN=0 taskset -c 10 $PY probe.py out/nr1_off_$r.json $DB/f_$r > out/nr1_off_$r.log 2>&1
  NAT=$N ARCADEDB_NATIVE_LIB=$LIB taskset -c 10 $PY probe.py out/nr1_on_$r.json $DB/o_$r > out/nr1_on_$r.log 2>&1
done
unset QUERIES
BACKEND=native NAT=$X taskset -c 10 $PY digest.py out/dig_before.json $DB/d1 > out/dig_before.log 2>&1
BACKEND=native NAT=$N ARCADEDB_NATIVE_LIB=$LIB ARCADEDB_NATIVE_NEXT_BIN=0 taskset -c 10 $PY digest.py out/dig_off.json $DB/d2 > out/dig_off.log 2>&1
BACKEND=native NAT=$N ARCADEDB_NATIVE_LIB=$LIB taskset -c 10 $PY digest.py out/dig_on.json $DB/d3 > out/dig_on.log 2>&1
BACKEND=jvm JVMDIR=$HOME/build-scratch/native-json-transport/main taskset -c 10 $PY digest.py out/dig_jvm.json $DB/d4 > out/dig_jvm.log 2>&1 || true
touch NR1_DONE
