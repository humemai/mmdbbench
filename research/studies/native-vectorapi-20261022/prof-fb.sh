#!/usr/bin/env bash
# After vapi-fb/build.done says rc=0: usage prof-fb.sh TAG (vapi-fb | vapi-compat-fb). Lists fallback compilations from the build log, then gdb-profiles the 50k build with the Panama provider forced
# (upstream's scalar override is skipped when the property is set). Provider proof: grep VectorizationProvider in fb-TAG-run.log. Untimed, direction only. Writes fb-TAG.done.
H=$(cd "$(dirname "$0")" && pwd); cd $H; tag=$1; L=$HOME/build-scratch/native-lib/$tag
grep -a -i -n -E "fallback|retry|retries" $L/build.log | cut -c1-300 > fb-$tag-fallbacks.txt
PY=$HOME/repos/humemai/arcadedb-embedded-python/.venv/bin/python; W=$HOME/build-scratch/native-lib/vecprof; mkdir -p $W
export PYTHONPATH=$HOME/build-scratch/wt-native-perf8/bindings/python/src VC_N=50000 VC_PTRACE=1 VC_LOAD=bulk ARCADEDB_BACKEND=native VC_PIDFILE=$H/fb.pid ARCADEDB_NATIVE_LIB=$L/libarcadedb.so
export ARCADEDB_NATIVE_ISOLATE_ARGS="-Djvector.vectorization_provider=panama"
rm -f fb.pid; bash ../native-spike-20261021/gdbprof7.sh $H/fb.pid $H/fb-$tag-gdb.txt 45 6 &
taskset -c 12,13 nice -n 10 $PY ../native-spike-20261021/vc7.py $W > fb-$tag-run.log 2>&1
wait; grep -a -E "VectorizationProvider|species|^LOAD_S" fb-$tag-run.log > fb-$tag-provider.txt
sed -i "s#native-gdb.txt#fb-$tag-gdb.txt#" /dev/null; echo done > fb-$tag.done
