#!/usr/bin/env bash
# REMOVE WHEN: the jvm-aot-ab study is finished. mini_py.sh PROG.py args...: the merged-main wheel, uv only (project rule). The SAME uv invocation for every arm and for cache creation (the cache records the installed jar paths). UV_OFFLINE=1 comes from the driver.
. "$(dirname "$0")/mini_env.sh"; cd "$H" && exec uv run --no-project --python $PYV --with "$WHEEL" python "$@"
