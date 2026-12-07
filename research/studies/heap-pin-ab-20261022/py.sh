#!/usr/bin/env bash
# py.sh PROG.py args...: run a program of this folder with the merged-main wheel (WHEEL=/path/arcadedb_embedded-*.whl), project rule: uv only.
H=$(cd "$(dirname "$0")" && pwd)
: "${WHEEL:?set WHEEL=/path/to/arcadedb_embedded wheel}"
cd "$H" && exec uv run --no-project --python 3.14 --with numpy --with "$WHEEL" python "$@"
