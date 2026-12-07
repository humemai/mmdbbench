#!/usr/bin/env bash
# REMOVE WHEN: TA-6 (BACKLOG-bindings.md) is decided and ArcadeData/arcadedb-python PR 244 is merged or dropped. PREPARED 2026-11-04, NOT RUN.
# run.sh WHEEL [SHAPE...]: UNTIMED probe of GraphBatch.create_vertices and new_edges per property shape (probe.py), one fresh process per shape, on the JVM wheel WHEEL (a main wheel: PATH says matrix/per-edge; a wheel built from the PR branch: json-bulk).
# The wheel is unzipped once into $BASE/x/<sha12> and put on PYTHONPATH (the wheel is py3-none-<platform>, so uv never sees it); cores 8-15 (the heavy lane's; never the timed pair 6,7), nice 0, uv only (--no-project --offline, Python 3.12, numpy 2.5.4, JPype1 1.7.1 as the paper-ingest probe).
# Output: $BASE/out-<sha12>/<shape>.log (full) and, on stdout, every INFO/PATH/RESULT/CHECK line. No timed lock, so the figures are orientation, never a speed claim.
set -u
H=$(cd "$(dirname "$0")" && pwd); BASE=${BASE:-$HOME/build-scratch/jvm-gb-shapes-probe-20261104}; CPUS=${CPUS:-8-15}
WHEEL=${1:?usage: run.sh WHEEL [SHAPE...]}; shift
[ "$CPUS" = 6,7 ] && { echo "run.sh: never the timed pair" >&2; exit 4; }
[ -s "$WHEEL" ] || { echo "run.sh: $WHEEL is missing" >&2; exit 1; }
SHAS=$(sha256sum "$WHEEL" | cut -d' ' -f1); S12=${SHAS:0:12}; TREE=$BASE/x/$S12; OUT=$BASE/out-$S12
mkdir -p "$BASE/x" "$OUT" "$BASE/work/cwd"
[ -d "$TREE/arcadedb" ] || { rm -rf "$TREE.tmp" && mkdir -p "$TREE.tmp" && unzip -q "$WHEEL" -d "$TREE.tmp" && mv "$TREE.tmp" "$TREE"; } || exit 1
echo "wheel $WHEEL sha256 $SHAS tree $TREE cpus $CPUS"
[ $# -gt 0 ] || set -- list_floats list_strings dict datetime scalar
export BENCH_WORK=$BASE/work/db; mkdir -p "$BENCH_WORK"
rc=0
for shape in "$@"; do
    log=$OUT/$shape.log
    (cd "$BASE/work/cwd" && exec env -u PYTHONPATH -u ARCADEDB_BACKEND -u ARCADEDB_NATIVE_LIB -u ARCADEDB_JVM_ARGS -u JAVA_TOOL_OPTIONS -u _JAVA_OPTIONS -u JDK_JAVA_OPTIONS PYTHONPATH="$TREE" EXPECT_TREE="$TREE" \
        taskset -c "$CPUS" nice -n 0 uv run --no-project --offline --python 3.12 --with numpy==2.5.4 --with JPype1==1.7.1 python "$H/probe.py" "$shape") > "$log" 2>&1
    r=$?
    [ $r = 0 ] || rc=1
    grep -a -E "^(INFO|PATH|RESULT|CHECK) |^Traceback|Error" "$log"
done
exit $rc
