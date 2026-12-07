#!/usr/bin/env bash
# REMOVE WHEN: the native parity fixes of the 2026-11-01 audit are merged. smoke.sh (2026-11-01): the new shared tests of branch fix/native-parity-drop
# (drop_type of a populated vertex/edge type; reads of a dropped or re-created vector index) against the PRE-FIX dev wheels: every new test must
# FAIL on the native wheel and PASS on the JVM wheel (proof that each new assert sees the native defect). Untimed, run as a MEASURE-QUEUE line.
set -u
H=$(cd "$(dirname "$0")" && pwd); WT=${WT:-$HOME/build-scratch/wt-parity}
NATIVE=$BUILD_SCRATCH/native-e353330c5c/dist/arcadedb-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl
JVM=$BUILD_SCRATCH/merged-wheels-pair-4d012f3114-e353330c5c/jvm-e353330c5c/arcadedb_jvm-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl
T=(tests/test_schema.py::TestTypeDeletion::test_drop_type_drops_a_populated_graph_type
   "tests/test_vector_index_introspection.py::TestWrapperAcrossRebuildAndDrop::test_dropped_index_raises_and_never_answers_empty"
   "tests/test_vector_index_introspection.py::TestWrapperAcrossRebuildAndDrop::test_a_recreated_index_reports_its_own_configuration")
cd "$WT" || exit 2
echo "branch commit $(git rev-parse --short HEAD), dirty files: $(git status --porcelain | wc -l)" > "$H/smoke.out"
for w in "$NATIVE" "$JVM"; do
  [ -f "$w" ] || { echo "missing wheel $w" >> "$H/smoke.out"; exit 2; }
  log="$H/smoke-$(basename "$w" .whl).log"
  uv run --no-project --python 3.12 --with "$w" --with pytest --with numpy python -m pytest "${T[@]}" -p no:cacheprovider -q -rA > "$log" 2>&1
  echo "rc=$? $(basename "$w")" >> "$H/smoke.out"
  grep -E "^(PASSED|FAILED|ERROR) " "$log" | sed 's/^/  /' >> "$H/smoke.out"
done
# expected: native 4 FAILED and 0 PASSED (2 drop_type params + 2 index tests), JVM 4 PASSED and 0 FAILED
nf=$(awk '/arcadedb-26/{f=1;next} /arcadedb_jvm/{f=0} f && /^  FAILED/' "$H/smoke.out" | wc -l)
np=$(awk '/arcadedb-26/{f=1;next} /arcadedb_jvm/{f=0} f && /^  PASSED/' "$H/smoke.out" | wc -l)
jp=$(awk '/arcadedb_jvm/{f=1;next} f && /^  PASSED/' "$H/smoke.out" | wc -l)
jf=$(awk '/arcadedb_jvm/{f=1;next} f && /^  (FAILED|ERROR)/' "$H/smoke.out" | wc -l)
echo "native failed $nf passed $np; jvm passed $jp failed $jf" >> "$H/smoke.out"
[ "$nf" = 4 ] && [ "$np" = 0 ] && [ "$jp" = 4 ] && [ "$jf" = 0 ] && { echo "SMOKE OK" >> "$H/smoke.out"; exit 0; }
echo "SMOKE UNEXPECTED" >> "$H/smoke.out"; exit 1
