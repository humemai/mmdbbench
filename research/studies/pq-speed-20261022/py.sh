#!/usr/bin/env bash
# py.sh PROG.py args...: host run with the synced-engine wheel (uv run --no-project --with ...; never uv pip). Used for the build and data prep (no memory cap).
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"
: "${WHEEL:?no wheel: set WHEEL=/path/arcadedb_embedded-*.whl (mini: conf/wheel-pq-sync)}"
cd "$H" && exec uv run --no-project --python 3.12 --with numpy --with "$WHEEL" python "$@"
