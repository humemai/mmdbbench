#!/usr/bin/env bash
# REMOVE WHEN: branch fix/remove-stale-pq-guard (ArcadeData/arcadedb-python#173) is merged. smoke-guard.sh (2026-11-01): the branch's new small-bucket test
# against the wheels of main dd45b53947 (which still have the guard): JVM must FAIL both parameters (the guard raises), native must PASS both.
set -u
H=$(cd "$(dirname "$0")" && pwd); WT=${WT:-$HOME/build-scratch/wt-pq-guard}
NATIVE=$BUILD_SCRATCH/native-dd45b53947-e353330c5c/dist/arcadedb-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl
JVM=$BUILD_SCRATCH/merged-wheels-pair-dd45b53947-e353330c5c/jvm/arcadedb_jvm-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl
T=tests/test_vector_product_quantization.py::TestProductQuantizationSmallBuckets
cd "$WT" || exit 2
echo "branch $(git rev-parse --short HEAD)" > "$H/smoke-guard.out"
for k in native jvm; do
  w=$NATIVE; [ $k = jvm ] && w=$JVM
  uv run --no-project --python 3.12 --with "$w" --with pytest --with numpy --with jpype1 python -m pytest "$T" -p no:cacheprovider -q -rA > "$H/smoke-guard-$k.log" 2>&1
  echo "$k rc=$?" >> "$H/smoke-guard.out"; grep -E "^(PASSED|FAILED|ERROR) " "$H/smoke-guard-$k.log" | cut -c1-200 | sed 's/^/  /' >> "$H/smoke-guard.out"
done
np=$(sed -n '/^native/,/^jvm/p' "$H/smoke-guard.out" | grep -c "^  PASSED"); jf=$(sed -n '/^jvm/,$p' "$H/smoke-guard.out" | grep -c "^  FAILED")
g=$(grep -c "requires at least pq_clusters" "$H/smoke-guard-jvm.log")
echo "native passed $np (want 2); jvm failed $jf (want 2), guard message lines $g (want >0)" >> "$H/smoke-guard.out"
[ "$np" = 2 ] && [ "$jf" = 2 ] && [ "$g" -gt 0 ] && { echo "SMOKE OK" >> "$H/smoke-guard.out"; exit 0; }
echo "SMOKE UNEXPECTED" >> "$H/smoke-guard.out"; exit 1
