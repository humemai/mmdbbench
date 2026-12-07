#!/usr/bin/env bash
# REMOVE WHEN: the study (README.md here) is reported or dropped.
# uvrun.sh ARM ARGS...: the one place the client environment is named. `uv run --no-project` with the shared pins of env.sh LIBS and the arm's own arcadedb driver wheel (arm_wheels), isolated
# (python -I). Offline unless UVFLAGS is empty. Never pip, never uv pip, never a bare python3.
# Copy of the old study's uvrun.sh plus ONE guard (added): the wheel file about to be installed must have the sha256 pinned for the arm. The wheel is installed BY ABSOLUTE PATH (--with /path/x.whl), never by name:
# X and Z use $H/wheels-released/<name>, T uses $H/wheels-transport/<name>. The two files have the same name and version 0.4.0 and are different paths, which is what keeps their uv environments apart.
set -eu
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"
ARM=$1; shift
W=$(arm_wheels "$ARM")
[ -z "$W" ] || [ -s "$W" ] || { echo "uvrun.sh: wheel missing: $W" >&2; exit 1; }
[ -z "$W" ] || [ "$(sha256sum < "$W" | cut -d' ' -f1)" = "$(arm_wheel_sha "$ARM")" ] || { echo "uvrun.sh: wheel $W differs from the sha256 pin of arm $ARM" >&2; exit 1; }
args=(run --no-project --no-config --python "$PY")
[ -n "$UVFLAGS" ] && args+=($UVFLAGS)
for l in $LIBS; do args+=(--with "$l"); done
[ -z "$W" ] || args+=(--with "$W")
exec uv "${args[@]}" python -I "$@"
