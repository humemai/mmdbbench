#!/usr/bin/env bash
# Runs the arms of README.md one after the other, one fresh process each, UNTIMED (wall-clock splits + GC logs, indicative).
# Always inside quiet_build, cores 8-13:
#   HEAVY_CPUS=8-13 NEED_GB=11 JOB_MEM_GB=13 bash ../../tools/quiet_build.sh bash run_all.sh
# env: OUT (default ./out), N (default 1000000), ARMS (space-separated tags, default all), REP (suffix, default r1)
set -u; A=$(cd "$(dirname "$0")" && pwd); OUT=${OUT:-$A/out}; N=${N:-1000000}; REP=${REP:-r1}; W=$HOME/build-scratch/native-json-transport
PY=$HOME/repos/humemai/arcadedb-embedded-python/.venv/bin/python; mkdir -p "$OUT" "$W/db"
# tag|BACKEND|MODE|COLS|IDX|extra env (words, e.g. N=100000 PROBE=1)
ALL="n-json-mixed-i0|native|json|mixed|0
n-json-mixed-i1|native|json|mixed|1
n-json-numvec-i0|native|json|numvec|0
n-json-numvec-i1|native|json|numvec|1
n-cols-numvec-i0|native|cols|numvec|0
n-cols-numvec-i1|native|cols|numvec|1
n-json-num-i0|native|json|num|0
n-cols-num-i0|native|cols|num|0
n-sql-mixed-i0|native|sql|mixed|0
n-probe-mixed-i0|native|json|mixed|0|N=100000 PROBE=1
n-probe-numvec-i0|native|json|numvec|0|N=100000 PROBE=1
j-json-mixed-i0|jvm-main|json|mixed|0
j-json-mixed-i1|jvm-main|json|mixed|1
j-json-numvec-i0|jvm-main|json|numvec|0
b-json-mixed-i0|jvm-branch|json|mixed|0
b-json-mixed-i1|jvm-branch|json|mixed|1
b-json-numvec-i0|jvm-branch|json|numvec|0
b-cols-mixed-i0|jvm-branch|cols|mixed|0
b-cols-mixed-i1|jvm-branch|cols|mixed|1
b-cols-numvec-i0|jvm-branch|cols|numvec|0
c-rows-mixed-i0|native|json|mixed|0|NAT=$HOME/build-scratch/native-columnar-ab/x/B
c-rows-mixed-i1|native|json|mixed|1|NAT=$HOME/build-scratch/native-columnar-ab/x/B
c-cols-mixed-i0|native|cols|mixed|0|NAT=$HOME/build-scratch/native-columnar-ab/x/B
c-cols-mixed-i1|native|cols|mixed|1|NAT=$HOME/build-scratch/native-columnar-ab/x/B
c-json-mixed-i0|native|json|mixed|0|NAT=$HOME/build-scratch/native-columnar-ab/x/B ARCADEDB_NATIVE_BULK=0
c-json-mixed-i1|native|json|mixed|1|NAT=$HOME/build-scratch/native-columnar-ab/x/B ARCADEDB_NATIVE_BULK=0
c-cols-numvec-i1|native|cols|numvec|1|NAT=$HOME/build-scratch/native-columnar-ab/x/B"
echo "$ALL" | while IFS='|' read -r tag be mode cols idx extra; do
  [ -n "${ARMS:-}" ] && case " $ARMS " in *" $tag "*) ;; *) continue;; esac
  t=$tag-$REP; [ -f "$OUT/$t.json" ] && continue
  if [ "$be" = native ]; then
    export ARCADEDB_NATIVE_ISOLATE_ARGS="-Xmx8g -XX:+PrintGC -XX:+VerboseGC"; unset ARCADEDB_JVM_ARGS
  else
    export ARCADEDB_JVM_ARGS="-XX:+UseSerialGC -Xmx8g -Xlog:gc,gc+age=trace,gc+heap=debug:file=$OUT/$t.gc:uptime,tags"; unset ARCADEDB_NATIVE_ISOLATE_ARGS
  fi
  s=$(date +%s)
  env BACKEND=$be MODE=$mode COLS=$cols IDX=$idx N=$N $extra timeout 1500 "$PY" -I "$A/probe.py" "$OUT/$t.json" "$W/db" > "$OUT/$t.log" 2>&1
  echo "rc=$? wall=$(( $(date +%s) - s ))s" > "$OUT/$t.rc"; echo "$t $(cat "$OUT/$t.rc")"
  rm -rf "$W/db"/pj_*
  gl="$OUT/$t.gc"; [ "$be" = native ] && gl="$OUT/$t.log"
  "$PY" -I "$A/gcparse.py" "$gl" > "$OUT/$t.gcsum" 2>/dev/null
done
date -Is > "$OUT/done-$REP"
