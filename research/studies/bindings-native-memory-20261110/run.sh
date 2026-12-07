#!/usr/bin/env bash
# REMOVE WHEN: the native-memory fix of #333 and #335 is merged (README.md in this folder).
# run.sh ARM TREE SHAPE REP OUTDIR: ONE cell (one fresh mem_probe.py process) on the cores the caller gives it. Start it only through
#   NEED_GB=6 JOB_MEM_GB=8 HEAVY_CPUS=12-15 bash ~/repos/humemai/arcadedb-embedded-python/.notes/bench/tools/quiet_build.sh bash run.sh ...
# (quiet_build.sh pins the cores and caps the memory); this script refuses to start on any cpu outside 12-15 (MP_CPUS in drive.sh picks 12-15, 12-13 or 14-15).
# The wheel invocation is the one of repros/bindings-ingest-profile-20261109/run.sh: uv run --no-project --offline --python 3.12 with the pinned
# numpy, pyarrow and pandas, python -I, the wheel tree first on sys.path (mem_probe.py does that), ISOLATE_ARGS = the wheel's default 50% heap written out.
# Env: MP_SMOKE=1 (small rows), MP_ISOLATE_EXTRA (more isolate options, e.g. -XX:+PrintGC), MP_CALLS, MP_TRACE.
set -euo pipefail
ARM=${1:?arm}; TREE=${2:?tree}; SHAPE=${3:?shape}; REP=${4:?rep}; OUT=${5:?outdir}
HERE=$(cd "$(dirname "$0")" && pwd)
allowed=$(awk '/^Cpus_allowed_list/{print $2}' /proc/self/status)
case "$allowed" in 12-15|12,13,14,15|12-13|14-15|12,13|14,15) ;; *) echo "run.sh: this process may run on cpus $allowed, not inside 12-15: refusing" >&2; exit 4;; esac
[ -d "$TREE/arcadedb" ] || { echo "run.sh: no wheel tree at $TREE" >&2; exit 2; }
mkdir -p "$OUT"
LABEL="$ARM-$SHAPE-r$REP"
W=$HOME/build-scratch/bindings-native-memory-20261110/work/$LABEL; rm -rf "$W"; mkdir -p "$W"
HEAPMB=$(awk '/MemTotal/{print int($2*0.5/1024)}' /proc/meminfo)
ISO="-Xmx${HEAPMB}m ${MP_ISOLATE_EXTRA:-}"
rc=0
( cd "$W" && env -u ARCADEDB_NATIVE_LIB -u ARCADEDB_BACKEND -u ARCADEDB_JVM_ARGS -u PYTHONPATH PYTHONDONTWRITEBYTECODE=1 ARCADEDB_NATIVE_ISOLATE_ARGS="$ISO" \
    MP_TREE="$TREE" MP_DB="$W/db" MP_SHAPE="$SHAPE" MP_ARM="$ARM" \
    timeout -k 20 1500 uv run --no-project --offline --python 3.12 --with numpy==2.5.4 --with pyarrow==26.0.0 --with pandas==3.1.0 \
    python -I "$HERE/mem_probe.py" > "$OUT/$LABEL.jsonl" 2> "$OUT/$LABEL.err" < /dev/null ) || rc=$?
printf 'rc=%s\n' "$rc" > "$OUT/$LABEL.rc"
rm -rf "$W"
[ "$rc" = 0 ] || { echo "run.sh: $LABEL exited $rc" >&2; exit "$rc"; }
