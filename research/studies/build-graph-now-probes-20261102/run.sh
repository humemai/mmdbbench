#!/usr/bin/env bash
# REMOVE WHEN: the build_graph_now probe study (README.md here) is reported or dropped.
# run.sh: every probe of probe.py on both packages, ONE fresh process per probe (uv run --no-project --with <wheel> python -I probe.py NAME), packages in turn (native first, then jvm).
# UNTIMED: no figure here is a timing result of record. Pinned to $CPUS (default 14,15, the heavy lane's cores); refuses the timed cores 6,7.
# Env: OUT (default ~/build-scratch/build-graph-now-probes-20261102), CPUS, PROBES, PACKAGES, NATIVE_WHEEL, JVM_WHEEL, UVFLAGS (default --offline: the uv cache already holds both wheels and their dependencies from the agent-memory runs; set UVFLAGS= once online if it does not),
#      ALLOW_OTHER_WHEEL=1 (skip the sha256 pin), KEEP=1 (keep the database copies), AM_HEAP (4g), PROBE_PREP, PROBE_N0, PROBE_NINS, PROBE_STALE (see probe.py).
# Output: $OUT/<probe>.<package>.log (the full output of one probe), $OUT/summary.txt (the RESULT lines and the CHECK FAIL lines), $OUT/pins.txt. Exit 0 when every probe ran and printed RESULT fails=0, 1 otherwise.
set -u
H=$(cd "$(dirname "$0")" && pwd)
OUT=${OUT:-$HOME/build-scratch/build-graph-now-probes-20261102}
CPUS=${CPUS:-14,15}
case $CPUS in 6,7|6|7) echo "run.sh: never on the timed cores 6,7" >&2; exit 4;; esac
PROBES=${PROBES:-"insert_after_build insert_after_build_q concurrent_query concurrent_insert kill9_during_build sigint_during_build"}
PACKAGES=${PACKAGES:-"native jvm"}
# the wheels of the agent-memory runs: native = OUT=ab-n10000-native-fixed (bindings dd45b53947, engine e353330c5c, with #163), jvm = OUT=ab-n10000 (bindings 4d012f3114, engine e353330c5c; the JVM build_graph_now is the same code in
# both JVM wheels, see README). JVM_WHEEL=<the dd45b53947 pair's jvm file> runs the matched one instead.
NATIVE_WHEEL=${NATIVE_WHEEL:-$HOME/build-scratch/native-dd45b53947-e353330c5c/dist/arcadedb-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl}
# 2026-11-02 review: the JVM default is the MATCHED pair's wheel (bindings dd45b53947 + engine e353330c5c, the same pair as the native wheel), so only the runtime differs between
# the two packages; the timed ab-n10000 run used the 4d012f3114 JVM wheel (sha256 a829d465...), reachable with JVM_WHEEL=<it> ALLOW_OTHER_WHEEL=1.
JVM_WHEEL=${JVM_WHEEL:-$HOME/build-scratch/merged-wheels-pair-dd45b53947-e353330c5c/jvm/arcadedb_jvm-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl}
NATIVE_SHA=47bea6e473191ab3028c027dcb1f4da57787194b02f179c5187acdb6456f4a09
JVM_SHA=2ea69133b1f31cc545ee7f815a67d8f36812cc698b141c60047135f0562a85f6
PY=${PY:-3.12}
UVFLAGS=${UVFLAGS---offline}
AM_HEAP=${AM_HEAP:-2g}   # 2026-11-02 review: the 37 MB databases need no 4g; 2g keeps the kill probes' parent + child under the 8 GB heavy gate (JOB_MEM_GB 7)
PREP=${PROBE_PREP:-$HOME/build-scratch/agent-memory-20261029/prep}
[ -f "$PREP/data/ins768.npy" ] && [ -f "$PREP/data/qset.npy" ] && [ -d "$PREP/db/n10000-inf" ] && [ -d "$PREP/db/n10000-def" ] || { echo "run.sh: the agent-memory prep is missing or incomplete: $PREP (agent-memory-20261028/prep.sh)" >&2; exit 3; }
mkdir -p "$OUT/work" || exit 1
: > "$OUT/summary.txt"
{ echo "started $(date -Is) cpus $CPUS heap $AM_HEAP py $PY uvflags '$UVFLAGS' kernel $(uname -r)"; grep -m1 'model name' /proc/cpuinfo; echo "prep $PREP"; sha256sum "$H/probe.py"; } > "$OUT/pins.txt"
FAILED=0
for pkg in $PACKAGES; do
  case $pkg in
    native) WHEEL=$NATIVE_WHEEL; WANT=$NATIVE_SHA;;
    jvm) WHEEL=$JVM_WHEEL; WANT=$JVM_SHA;;
    *) echo "run.sh: unknown package $pkg (native|jvm)" >&2; exit 2;;
  esac
  [ -s "$WHEEL" ] || { echo "run.sh: wheel missing: $WHEEL" >&2; exit 3; }
  GOT=$(sha256sum "$WHEEL" | cut -d' ' -f1)
  if [ "$GOT" != "$WANT" ] && [ -z "${ALLOW_OTHER_WHEEL:-}" ]; then echo "run.sh: $WHEEL is not the wheel of the agent-memory runs (sha256 $GOT != $WANT); ALLOW_OTHER_WHEEL=1 to run it anyway" >&2; exit 3; fi
  echo "package $pkg wheel $WHEEL sha256 $GOT" >> "$OUT/pins.txt"
  UVRUN=(uv run --no-project); [ -n "$UVFLAGS" ] && UVRUN+=($UVFLAGS); UVRUN+=(--python "$PY" --with "$WHEEL" --with numpy python -I)
  for probe in $PROBES; do
    W=$OUT/work/$pkg.$probe; LOG=$OUT/$probe.$pkg.log
    rm -rf "${W:?}" && mkdir -p "$W" || exit 1
    echo "$(date +%T) $probe on $pkg"
    env -u ARCADEDB_NATIVE_LIB -u ARCADEDB_BACKEND -u ARCADEDB_JVM_ARGS -u ARCADEDB_NATIVE_ISOLATE_ARGS -u PYTHONPATH ARCADEDB_VECTOR_PROVIDER=native \
      AM_PKG=$pkg AM_HEAP=$AM_HEAP PROBE_PREP=$PREP PROBE_WORK=$W \
      taskset -c "$CPUS" "${UVRUN[@]}" "$H/probe.py" "$probe" > "$LOG" 2>&1 < /dev/null
    rc=$?
    # markers are extracted with -o: the engine's log lines can end without a newline and get glued in front of ours
    RES=$(grep -aoE "RESULT fails=[0-9]+ probe=[a-z0-9_]+ package=[a-z]+" "$LOG" | tail -1)
    case $RES in "RESULT fails=0 probe=$probe package=$pkg") [ $rc = 0 ] || FAILED=$((FAILED + 1));; *) FAILED=$((FAILED + 1));; esac
    { echo "${RES:-RESULT MISSING probe=$probe package=$pkg rc=$rc}"; grep -aoE "CHECK FAIL.*" "$LOG" | sed "s/^/  [$probe $pkg] /"; grep -aoE "OBS gil_during_build=[a-z]+" "$LOG" | sed "s/^/  [$probe $pkg] /"; } >> "$OUT/summary.txt"
    echo "$(date +%T) $probe on $pkg done rc $rc (log $LOG)"
    [ -z "${KEEP:-}" ] && rm -rf "${W:?}"
  done
done
cat "$OUT/summary.txt"
echo "finished $(date -Is) probes failed or missing: $FAILED" | tee -a "$OUT/pins.txt"
[ "$FAILED" = 0 ] && echo ALLDONE
[ "$FAILED" = 0 ]
