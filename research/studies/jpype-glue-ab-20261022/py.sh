#!/usr/bin/env bash
# py.sh PROG.py ARM args...: run a program of this folder with the wheel of the arm (WHEEL_MAIN, WHEEL_BRANCH = the two wheels of make_arms.py). Project rule: uv only.
# PY (default 3.14) must match the wheels' python tag. ENVSH (optional) is sourced first (mini: ~/ab-2610/conf/env.sh puts uv on the PATH and its caches under scratch).
H=$(cd "$(dirname "$0")" && pwd)
[ -z "${ENVSH:-}" ] || . "$ENVSH"
case "${2:-}" in main) W=${WHEEL_MAIN:?set WHEEL_MAIN};; branch) W=${WHEEL_BRANCH:?set WHEEL_BRANCH};; *) echo "py.sh PROG.py main|branch ..." >&2; exit 2;; esac
cd "$H" && exec uv run --no-project --python "${PY:-3.14}" --with numpy --with "$W" python "$@"
