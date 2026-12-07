#!/usr/bin/env bash
# REMOVE WHEN: the native-maxheap50-ab-laptop study (README in this folder) is finished.
# flagcheck.sh "<isolate args>" [CPUS]: one untimed process of flagcheck.py on the pinned dev1 wheel (env.sh), cores 0-3 by default (never 6,7).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"; CPUS=${2:-0-3}; mkdir -p "$BENCH_WORK"
[ -d "$NAT/arcadedb_native" ] || { mkdir -p "$NAT"; unzip -q -o "$WHEEL" -d "$NAT" || exit 1; }
cd "$H" && env -u ARCADEDB_NATIVE_LIB -u PYTHONPATH ARCADEDB_BACKEND=native ARCADEDB_NATIVE_ISOLATE_ARGS="${1:-}" PYTHONPATH="$ALIAS:$NAT" taskset -c "$CPUS" "$PY" flagcheck.py 2>&1 | grep -a -E "^(RESULT|FAIL)|Error"
