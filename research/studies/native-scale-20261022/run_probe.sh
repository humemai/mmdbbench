#!/usr/bin/env bash
# Laptop probe, UNTIMED (directions only, not ab.py): native image vs JVM wheel at an 8 GB heap, 1/4/8 client threads.
# Started by start_probe.sh inside quiet_build.sh (declared NEED_GB=12). One process per config, sequential; each writes out/<tag>.{json,log,gc.log}; ends with the .done marker.
# 2026-10-22: edit this file only by writing a new file and mv (running bash reads by offset).
H=$(cd "$(dirname "$0")" && pwd); cd "$H"; mkdir -p out
PY=$HOME/repos/humemai/arcadedb-embedded-python/.venv/bin/python; W=$HOME/build-scratch/native-scale; mkdir -p $W/db
DRIVER=$H/scale_probe.py
HEAP=${SP_HEAP:-8g}
# tag|backend|threads|extra run-time options (native: image isolate options; jvm: JVM options)
CFG=(
 "jvm-t1|jvm|1|"
 "native-t1|native|1|"
 "jvm-t4|jvm|4|"
 "native-t4|native|4|"
 "jvm-t8|jvm|8|"
 "native-t8|native|8|"
 "native-t8-xmn2g|native|8|-Xmn2g"
 "native-t8-adaptive|native|8|-XX:InitialCollectionPolicy=Adaptive"
)
[ -n "${SP_ONLY:-}" ] && { n=(); for c in "${CFG[@]}"; do case " $SP_ONLY " in *" ${c%%|*} "*) n+=("$c");; esac; done; CFG=("${n[@]}"); }
for c in "${CFG[@]}"; do
  IFS='|' read -r tag backend T extra <<< "$c"
  [ -f out/$tag.json ] && { echo "skip $tag (done)"; continue; }
  echo "$(date +%T) start $tag"
  ( export SP_BACKEND=$backend SP_T=$T SP_TAG=$tag
    if [ $backend = native ]; then P=$W/nat; export ARCADEDB_NATIVE_ISOLATE_ARGS="-Xmx$HEAP -XX:+PrintGC $extra"
    else P=$W/jvm; export ARCADEDB_JVM_ARGS="-Xmx$HEAP -Xlog:gc*,gc+init:file=$H/out/$tag.gc.log:time,uptime $extra"; fi
    timeout ${SP_RUN_TIMEOUT:-5400} $PY -I -c "import sys,runpy; sys.path.insert(0,'$P'); sys.argv=['x','$H/out/$tag.json','$W/db']; runpy.run_path('$DRIVER', run_name='__main__')" > out/$tag.log 2>&1; echo "rc=$?" >> out/$tag.rc )
  # native prints its GC lines on stdout: keep them as the gc log
  [ $backend = native ] && grep -a -E '\] GC\([0-9]+\) Pause ' out/$tag.log > out/$tag.gc.log
  echo "$(date +%T) end $tag $(tail -1 out/$tag.rc)"
done
echo "$(date -Is)" > "$H/native-scale-probe.done"
