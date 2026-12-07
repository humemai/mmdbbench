#!/usr/bin/env bash
# One confirming native run (dev1 wheel, docs+graph, 1 client thread, GC logs): same as run_native.sh "default" but with -Xms8g (initial heap = max heap).
# Source says the initial eden is (128 MB heap / 2 - 2 x 8 MB survivors) = 48 MB and Adaptive2 never grows it while its goals are met; -Xms8g makes initialYoung = maxYoung.
# Run inside quiet_build.sh (NEED_GB=12 JOB_MEM_GB=13), HEAVY_CPUS=4,5,8-15. UNTIMED.
set -u; A=$(cd "$(dirname "$0")" && pwd); S=$A/../gc-split-native-20261023; W=$HOME/build-scratch/gc-split
PY=$HOME/repos/humemai/arcadedb-embedded-python/.venv/bin/python; OUT=$A/out-native-xms; mkdir -p $OUT $W/db
tag=xms8g
( export SP_BACKEND=native SP_T=1 SP_TAG=native-$tag SP_STOP=graph SP_NDOC=3000000 SP_NV=1000000 SP_NE=3000000 ARCADEDB_NATIVE_ISOLATE_ARGS="-Xmx8g -Xms8g -XX:+PrintGC -XX:+VerboseGC -XX:+PrintGCTimes"
  timeout 3000 $PY -I -c "import sys,runpy; sys.path.insert(0,'$W/nat'); sys.argv=['x','$OUT/native-$tag.json','$W/db']; runpy.run_path('$S/scale_probe.py', run_name='__main__')" > $OUT/native-$tag.log 2>&1; echo "rc=$?" > $OUT/native-$tag.rc )
date -Is > $OUT/done
