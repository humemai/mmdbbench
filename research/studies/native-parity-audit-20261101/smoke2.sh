#!/usr/bin/env bash
# REMOVE WHEN: branch fix/native-index-parity is merged. smoke2.sh (2026-11-01): its new tests against the PRE-FIX dev wheels. Native must fail
# drop_missing_index_force_is_a_no_op, create_unique_full_text_index_is_refused and the identity test, and pass the force control; JVM must pass the
# three schema tests (the identity test is native-only: test_native_point_read.py is not run on JVM). Untimed, a MEASURE-QUEUE line.
set -u
H=$(cd "$(dirname "$0")" && pwd); WT=${WT:-$HOME/build-scratch/wt-index-parity}
NATIVE=$BUILD_SCRATCH/native-e353330c5c/dist/arcadedb-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl
JVM=$BUILD_SCRATCH/merged-wheels-pair-4d012f3114-e353330c5c/jvm-e353330c5c/arcadedb_jvm-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl
S=(tests/test_schema.py::TestIndexDeletion::test_drop_missing_index_force_is_a_no_op tests/test_schema.py::TestIndexCreation::test_create_unique_full_text_index_is_refused tests/test_schema.py::TestIndexDeletion::test_drop_existing_index_force)
I=tests/test_native_point_read.py::test_identity_of_a_record_whose_rid_came_as_an_rid_object
cd "$WT" || exit 2
echo "branch $(git rev-parse --short HEAD), dirty files: $(git status --porcelain | wc -l)" > "$H/smoke2.out"
run() { uv run --no-project --python 3.12 --with "$1" --with pytest --with numpy python -m pytest "${@:2}" -p no:cacheprovider -q -rA > "$H/smoke2-$3.log" 2>&1; }
uv run --no-project --python 3.12 --with "$NATIVE" --with pytest --with numpy python -m pytest "${S[@]}" "$I" -p no:cacheprovider -q -rA > "$H/smoke2-native.log" 2>&1
echo "native rc=$?" >> "$H/smoke2.out"; grep -E "^(PASSED|FAILED|ERROR) " "$H/smoke2-native.log" | sed 's/^/  /' >> "$H/smoke2.out"
uv run --no-project --python 3.12 --with "$JVM" --with pytest --with numpy python -m pytest "${S[@]}" -p no:cacheprovider -q -rA > "$H/smoke2-jvm.log" 2>&1
echo "jvm rc=$?" >> "$H/smoke2.out"; grep -E "^(PASSED|FAILED|ERROR) " "$H/smoke2-jvm.log" | sed 's/^/  /' >> "$H/smoke2.out"
nf=$(sed -n '/^native/,/^jvm/p' "$H/smoke2.out" | grep -c "^  FAILED"); np=$(sed -n '/^native/,/^jvm/p' "$H/smoke2.out" | grep -c "^  PASSED.*test_drop_existing_index_force")
jp=$(sed -n '/^jvm/,$p' "$H/smoke2.out" | grep -c "^  PASSED"); jf=$(sed -n '/^jvm/,$p' "$H/smoke2.out" | grep -c -E "^  (FAILED|ERROR)")
echo "native failed $nf (want 3), control passed $np (want 1); jvm passed $jp (want 3), failed $jf (want 0)" >> "$H/smoke2.out"
[ "$nf" = 3 ] && [ "$np" = 1 ] && [ "$jp" = 3 ] && [ "$jf" = 0 ] && { echo "SMOKE OK" >> "$H/smoke2.out"; exit 0; }
echo "SMOKE UNEXPECTED" >> "$H/smoke2.out"; exit 1
