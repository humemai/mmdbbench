#!/usr/bin/env bash
# run_one.sh ARM WL : one fresh process. ARM = T (Temurin wheel) | S (Semeru wheel) | C (Semeru + shared class cache) | N (native wheel). Prints the whole raw output (stdout+stderr, unfiltered) to stdout.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"; ARM=$1; WL=$2; cd "$H"
case $ARM in
  T) env -u ARCADEDB_BACKEND -u ARCADEDB_NATIVE_LIB -u ARCADEDB_NATIVE_ISOLATE_ARGS -u PYTHONPATH -u ARCADEDB_JVM_ARGS taskset -c $CPUS \
       uv run --no-project --offline --python $PYV --with "numpy==$NP" --with "JPype1==$JP" --with "$WHEEL_TEM" python probe.py $WL 2>&1 ;;
  S) env -u ARCADEDB_BACKEND -u ARCADEDB_NATIVE_LIB -u ARCADEDB_NATIVE_ISOLATE_ARGS -u PYTHONPATH -u ARCADEDB_JVM_ARGS taskset -c $CPUS \
       uv run --no-project --offline --python $PYV --with "numpy==$NP" --with "JPype1==$JP" --with "$WHEEL_SEM" python probe.py $WL 2>&1 ;;
  C) mkdir -p "$SCC_DIR"
     env -u ARCADEDB_BACKEND -u ARCADEDB_NATIVE_LIB -u ARCADEDB_NATIVE_ISOLATE_ARGS -u PYTHONPATH ARCADEDB_JVM_ARGS="-Xshareclasses:cacheDir=$SCC_DIR,name=arcadedb -Xscmx200m" taskset -c $CPUS \
       uv run --no-project --offline --python $PYV --with "numpy==$NP" --with "JPype1==$JP" --with "$WHEEL_SEM" python probe.py $WL 2>&1 ;;
  N) env -u ARCADEDB_NATIVE_LIB -u ARCADEDB_JVM_ARGS ARCADEDB_BACKEND=native ARCADEDB_NATIVE_ISOLATE_ARGS="-Xmx4g" PYTHONPATH="$H/alias" taskset -c $CPUS \
       uv run --no-project --offline --python $PYV --with "numpy==$NP" --with "$WHEEL_NATIVE" python probe.py $WL 2>&1 ;;
  *) echo "unknown arm $ARM"; exit 2 ;;
esac
