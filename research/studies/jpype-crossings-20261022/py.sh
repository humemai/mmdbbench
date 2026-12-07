#!/usr/bin/env bash
# py.sh PROG.py args...: run a program of this folder with a wheel (WHEEL=/path/arcadedb_embedded-*.whl), project rule: uv only.
# PY (default 3.14) must match the wheel's tag (cp314 / cp312).
H=$(cd "$(dirname "$0")" && pwd)
: "${WHEEL:?set WHEEL=/path/to/arcadedb_embedded wheel}"
cd "$H" && exec uv run --no-project --python "${PY:-3.14}" --with numpy --with "$WHEEL" python "$@"
