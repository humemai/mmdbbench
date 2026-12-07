#!/usr/bin/env bash
# py.sh PROG.py args...: run a program of this folder with the 26.10.2 wheel (WHEEL=/path/arcadedb_embedded-*.whl). Same uv recipe as the bindings study's py.sh
# (uv run --no-project --python 3.12 --with ...), but only numpy besides the wheel. UV_OFFLINE=1 is set by calib_aa.sh after its warm-up run.
H=$(cd "$(dirname "$0")" && pwd)
. "$HOME/ab-2610/conf/env.sh"   # uv from ~/ab-2610/bin, caches under scratch/
: "${WHEEL:?set WHEEL=/path/to/arcadedb_embedded wheel}"
cd "$H" && exec uv run --no-project --python 3.12 --with numpy --with "$WHEEL" python "$@"
