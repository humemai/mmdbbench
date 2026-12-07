#!/usr/bin/env bash
# py.sh PROG.py args...: run a program of this folder with the merged-main wheel, project rule: uv only. The SAME uv invocation for every arm and for cache creation (the cache records the installed jar paths).
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"; cd "$H" && exec uv run --no-project --offline --python $PYV --with "JPype1==$JP" --with "$WHEEL" python "$@"
