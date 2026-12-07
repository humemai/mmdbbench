#!/usr/bin/env bash
# run_probe.sh <script> <jvm|native> <args...>  : run a probe against the unpacked wheel with nice 19
set -u
script="$1"
which="$2"
shift 2
W=$BUILD_SCRATCH/audit-20261124-wheels
if [ "$which" = jvm ]; then
    deps=(--with jpype1 --with numpy --with pyarrow)
else
    deps=(--with numpy --with pyarrow)
fi
cd "$W" || exit 1
PYTHONPATH="$W/x-$which" nice -n 19 uv run --no-project --python 3.12 "${deps[@]}" python "$script" "$@"
