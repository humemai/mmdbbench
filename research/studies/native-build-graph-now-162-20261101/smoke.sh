#!/usr/bin/env bash
# REMOVE WHEN: ArcadeData/arcadedb-python#162 is merged. smoke.sh (2026-11-01): the new regression test of #162 (TestBuildGraphNow in
# tests/test_vector_index_introspection.py, branch fix/162-native-build-graph-now) against the wheels that predate the fix:
# the native dev wheel must FAIL it (build_graph_now() leaves graphNodeCount at 200), the JVM dev wheel must PASS it.
# The fixed native image is built and tested by the PR's own test-native.yml run. Run as a MEASURE-QUEUE line (untimed smoke).
set -u
H=$(cd "$(dirname "$0")" && pwd); WT=${WT:-$HOME/build-scratch/wt-162}
NATIVE=$BUILD_SCRATCH/native-e353330c5c/dist/arcadedb-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl
JVM=$BUILD_SCRATCH/merged-wheels-pair-4d012f3114-e353330c5c/jvm-e353330c5c/arcadedb_jvm-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl
T=tests/test_vector_index_introspection.py::TestBuildGraphNow
cd "$WT" || exit 2
echo "branch commit $(git rev-parse --short HEAD)" > "$H/smoke.out"
for w in "$NATIVE" "$JVM"; do
  [ -f "$w" ] || { echo "missing wheel $w" >> "$H/smoke.out"; exit 2; }
  uv run --no-project --python 3.12 --with "$w" --with pytest --with numpy python -m pytest "$T" -p no:cacheprovider -q > "$H/smoke-$(basename "$w" .whl).log" 2>&1
  echo "rc=$? $(basename "$w")" >> "$H/smoke.out"
done
# the expected outcome: native rc 1 (the new assert fails), JVM rc 0
n=$(sed -n 2p "$H/smoke.out"); j=$(sed -n 3p "$H/smoke.out")
case "$n $j" in "rc=1 arcadedb-"*" rc=0 arcadedb_jvm-"*) echo "SMOKE OK: old native fails, JVM passes" >> "$H/smoke.out"; exit 0;; esac
echo "SMOKE UNEXPECTED" >> "$H/smoke.out"; exit 1
