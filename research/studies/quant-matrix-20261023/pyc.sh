#!/usr/bin/env bash
# pyc.sh PROG.py args...: the same uv recipe inside a memory-capped container. Env: CAP (docker --memory, --memory-swap equal: no swap; page cache counts), HEAP (JVM -Xmx via BENCH_HEAP),
# CPUS (cpuset), NAME (must start with mab-: stage_lib's wait_alone ignores mab-* containers), DBDIR (-> /db rw), QDIR (-> /q ro). uv, its cache and its managed python are mounted at their host paths (venv symlinks stay valid), UV_OFFLINE=1.
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"
: "${WHEEL:?}"; : "${CAP:?}"; : "${HEAP:?}"; : "${CPUS:?}"; : "${NAME:?}"; : "${DBDIR:?}"; : "${QDIR:?}"
UVBIN=$(command -v uv); UVC=${UV_CACHE_DIR:-$(uv cache dir)}; UVP=${UV_PYTHON_INSTALL_DIR:-$(uv python dir)}; mkdir -p "$UVC" "$UVP"
exec docker run --rm --name "$NAME" --cpuset-cpus "$CPUS" --memory "$CAP" --memory-swap "$CAP" --user "$(id -u):$(id -g)" -e HOME=/tmp/h \
  -e UV_CACHE_DIR="$UVC" -e UV_PYTHON_INSTALL_DIR="$UVP" -e UV_OFFLINE=1 -e UV_PYTHON_PREFERENCE=only-managed -e PYTHONDONTWRITEBYTECODE=1 -e BENCH_HEAP="$HEAP" \
  -v "$UVBIN:$UVBIN:ro" -v "$UVC:$UVC" -v "$UVP:$UVP" -v "$(dirname "$WHEEL"):$(dirname "$WHEEL"):ro" -v "$H:/src:ro" -v "$DBDIR:/db" -v "$QDIR:/q:ro" -w /src \
  "$PYIMAGE" "$UVBIN" run --no-project --python 3.12 --with numpy --with "$WHEEL" python "$@"
