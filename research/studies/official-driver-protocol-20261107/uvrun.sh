#!/usr/bin/env bash
# REMOVE WHEN: the study (README.md here) is reported or dropped.
# uvrun.sh ARM ARGS...: the one place the client environment is named. `uv run --no-project` with the shared pins of env.sh LIBS and the arm's own arcadedb driver wheel (arm_wheels), isolated
# (python -I). Offline unless UVFLAGS is empty. Never pip, never uv pip, never a bare python3.
set -eu
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"
ARM=$1; shift
W=$(arm_wheels "$ARM")
[ -z "$W" ] || [ -s "$W" ] || { echo "uvrun.sh: wheel missing: $W (fetch.sh)" >&2; exit 1; }
args=(run --no-project --no-config --python "$PY")
[ -n "$UVFLAGS" ] && args+=($UVFLAGS)
for l in $LIBS; do args+=(--with "$l"); done
[ -z "$W" ] || args+=(--with "$W")
exec uv "${args[@]}" python -I "$@"
