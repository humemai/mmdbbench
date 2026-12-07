#!/usr/bin/env bash
# run.sh: extracts the matched dev native wheel (bindings 4d012f3114, engine e353330c5c; its lib.py predates #154, so nothing sets
# ARCADEDB_VECTOR_PROVIDER) without libjvector-x86_64.so, which makes it the macOS/Windows situation, and runs both probe cases in
# fresh processes on cores 14,15. Output: probe.out next to this script.
set -euo pipefail
H="$(cd "$(dirname "$0")" && pwd)"
W=$BUILD_SCRATCH/native-e353330c5c/dist/arcadedb-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl
T=$BUILD_SCRATCH/tmp/diag-provider-order-20261031
[ -f "$W" ]
rm -rf "${T:?}" && mkdir -p "$T/pkg" "$T/work"
unzip -q "$W" -d "$T/pkg"
rm "$T/pkg/arcadedb/_native/libjvector-x86_64.so"
sha256sum "$W" > "$H/probe.out"
for c in diag-first db-first; do
  env -u ARCADEDB_VECTOR_PROVIDER BENCH_WORK="$T/work" ARCADEDB_LOG_DIR="$T/log-$c" PYTHONPATH="$T/pkg" \
    taskset -c 14,15 uv run --no-project --python 3.12 --with numpy python "$H/probe.py" "$c" 2>&1 | grep -o 'PROBE .*' >> "$H/probe.out"
done
cat "$H/probe.out"
rm -rf "${T:?}"
