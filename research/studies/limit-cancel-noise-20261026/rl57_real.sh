#!/usr/bin/env bash
# rl57_real.sh ARM(A|B) WIDTH RUNS OUTDIR: the real rt_ab.py of the result-transport study on cp -r copies of its dry template, output UNFILTERED
S=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/result-transport-ab-laptop-20261026
ARM=$1; WL=$2; RUNS=$3; OUT=$4; mkdir -p "$OUT"
export RT_ROWS=100000 RT_COUNTS=1000,10000,100000 RT_TMPL=$HOME/build-scratch/result-transport-ab/template-dry CPUS=14,15 H=$S
. "$S/env.sh" || exit 1
case $ARM in
  A) TREE=$TREE_N; EXP=native; DEPS=(); NATIVE_ARGS=$ISOLATE_ARGS;;
  B) TREE=$TREE_J; EXP=jvm; DEPS=(--with "JPype1==$JP"); NATIVE_ARGS=;;
esac
hits=0
for i in $(seq 1 "$RUNS"); do
  W=$OUT/w.$ARM.$WL; rm -rf "$W"; mkdir -p "$W"; cp -r "$TMPL/$WL/db" "$W/db"; sync
  env -u ARCADEDB_NATIVE_LIB -u ARCADEDB_BACKEND -u ARCADEDB_JVM_ARGS -u ARCADEDB_NATIVE_ISOLATE_ARGS -u PYTHONPATH ARCADEDB_NATIVE_ISOLATE_ARGS="$NATIVE_ARGS" PYTHONPATH="$TREE:$S" RT_DB="$W/db" RT_EXPECT="$EXP" RT_ROWS="$RT_ROWS" RT_COUNTS="$RT_COUNTS" RT_PATHS="${RT_PATHS:-iter_get,iter_dict}" \
    taskset -c "$CPUS" uv run --no-project --offline --python "$PYV" --with "numpy==$NP" --with "pyarrow==$PA" --with "pandas==$PD" --with "polars==$PL" ${DEPS[@]+"${DEPS[@]}"} python "$PROG" "$WL" "$ARM" > "$OUT/$ARM.$WL.$i.log" 2>&1 < /dev/null
  if grep -q "read lock" "$OUT/$ARM.$WL.$i.log"; then hits=$((hits + 1)); echo "$ARM $WL run $i: HIT"; else rm -f "$OUT/$ARM.$WL.$i.log"; fi
done
rm -rf "$W"; echo "ARM=$ARM WL=$WL RUNS=$RUNS HITS=$hits"
