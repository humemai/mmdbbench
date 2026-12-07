#!/usr/bin/env bash
# pycb.sh PROG.py args... (or PYC_RAW=1: any command): pyc.sh plus the mounts of the build-memory phase: DATA -> /data (ro), OUTD -> /out (rw: logs, GC logs, memory samples), JARS -> /jars (ro, the engine's jvector jars),
# and ARCADEDB_JVM_ARGS passed on (the GC log of the build). Same container machinery as pyc.sh (cap, no swap, cpuset, --user). Written new, pyc.sh is untouched.
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"
: "${WHEEL:?}"; : "${CAP:?}"; : "${HEAP:?}"; : "${CPUS:?}"; : "${NAME:?}"; : "${DBDIR:?}"; : "${QDIR:?}"; : "${DATA:?}"; : "${OUTD:?}"; : "${JARS:?}"
UVBIN=$(command -v uv); UVC=${UV_CACHE_DIR:-$(uv cache dir)}; UVP=${UV_PYTHON_INSTALL_DIR:-$(uv python dir)}; mkdir -p "$UVC" "$UVP"
if [ "${PYC_RAW:-0}" = 1 ]; then RUN=("$@"); else RUN=("$UVBIN" run --no-project --python 3.12 --with numpy --with "$WHEEL" python "$@"); fi
exec docker run --rm --name "$NAME" --cpuset-cpus "$CPUS" --memory "$CAP" --memory-swap "$CAP" --user "$(id -u):$(id -g)" -e HOME=/tmp/h \
  -e UV_CACHE_DIR="$UVC" -e UV_PYTHON_INSTALL_DIR="$UVP" -e UV_OFFLINE=1 -e UV_PYTHON_PREFERENCE=only-managed -e PYTHONDONTWRITEBYTECODE=1 -e BENCH_HEAP="$HEAP" -e BUILD_MEM=1 ${ARCADEDB_JVM_ARGS:+-e ARCADEDB_JVM_ARGS="$ARCADEDB_JVM_ARGS"} \
  -v "$UVBIN:$UVBIN:ro" -v "$UVC:$UVC" -v "$UVP:$UVP" -v "$(dirname "$WHEEL"):$(dirname "$WHEEL"):ro" -v "$H:/src:ro" -v "$DBDIR:/db" -v "$QDIR:/q:ro" -v "$DATA:/data:ro" -v "$OUTD:/out" -v "$JARS:/jars:ro" -w /src \
  "$PYIMAGE" "${RUN[@]}"
