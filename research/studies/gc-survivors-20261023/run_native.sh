#!/usr/bin/env bash
# Native (dev1 wheel) docs+graph phases at 1 client thread with GC logs, once per engine page-size setting (config only, no GC flag differs between arms). UNTIMED.
# Run inside quiet_build.sh (NEED_GB=12 JOB_MEM_GB=13). Arms: default | bucket256k (bucketDefaultPageSize=262144) | index64k (indexDefaultPageSize=65536)
set -u; A=$(cd "$(dirname "$0")" && pwd); S=$A/../gc-split-native-20261023; W=$HOME/build-scratch/gc-split
PY=$HOME/repos/humemai/arcadedb-embedded-python/.venv/bin/python; OUT=$A/out-native; mkdir -p $OUT $W/db
for arm in default "bucket256k -Darcadedb.bucketDefaultPageSize=262144" "index64k -Darcadedb.indexDefaultPageSize=65536"; do
  tag=${arm%% *}; extra=""; [ "$tag" != "$arm" ] && extra=${arm#* }
  [ -f $OUT/native-$tag.json ] && continue
  ( export SP_BACKEND=native SP_T=1 SP_TAG=native-$tag SP_STOP=graph SP_NDOC=3000000 SP_NV=1000000 SP_NE=3000000 ARCADEDB_NATIVE_ISOLATE_ARGS="-Xmx8g -XX:+PrintGC -XX:+VerboseGC -XX:+PrintGCTimes $extra"
    timeout 3000 $PY -I -c "import sys,runpy; sys.path.insert(0,'$W/nat'); sys.argv=['x','$OUT/native-$tag.json','$W/db']; runpy.run_path('$S/scale_probe.py', run_name='__main__')" > $OUT/native-$tag.log 2>&1; echo "rc=$?" > $OUT/native-$tag.rc )
done
date -Is > $OUT/done
