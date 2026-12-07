#!/usr/bin/env bash
# REMOVE WHEN: branch test/shared-vector-tests is merged or dropped. run.sh (2026-11-01): discovery run of the 14 vector tests rewritten from NA-JVM to
# shared (worktree ~/build-scratch/wt-shared-tests) against the pre-fix dev wheels: the whole of tests/test_vector.py and tests/test_vector_params_verification.py.
# JVM must pass everything; a native FAILED is a lead (bad rewrite or a native bug). Untimed, run as a MEASURE-QUEUE line. Exit 0 when both runs produced a summary.
set -u
H=$(cd "$(dirname "$0")" && pwd); WT=${WT:-$HOME/build-scratch/wt-shared-tests}
NATIVE=${NATIVE:-$BUILD_SCRATCH/native-e353330c5c/dist/arcadedb-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl}
JVM=${JVM:-$BUILD_SCRATCH/merged-wheels-pair-4d012f3114-e353330c5c/jvm-e353330c5c/arcadedb_jvm-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl}
TAG=${TAG:-}
cd "$WT" || exit 2
echo "branch commit $(git rev-parse --short HEAD), dirty files: $(git status --porcelain | wc -l)" > "$H/run$TAG.out"
ok=0
for w in "$NATIVE" "$JVM"; do
  [ -f "$w" ] || { echo "missing wheel $w" >> "$H/run$TAG.out"; exit 2; }
  k=$(case "$w" in *arcadedb_jvm*) echo jvm;; *) echo native;; esac)
  uv run --no-project --python 3.12 --with "$w" --with pytest --with numpy --with jpype1 python -m pytest tests/test_vector.py tests/test_vector_params_verification.py -p no:cacheprovider -q -rfEs > "$H/$k$TAG.log" 2>&1
  echo "== $k rc=$?" >> "$H/run$TAG.out"
  tail -n 1 "$H/$k$TAG.log" >> "$H/run$TAG.out"
  grep -E "^(FAILED|ERROR) " "$H/$k$TAG.log" | cut -c1-220 >> "$H/run$TAG.out"
  echo "NA-JVM skips: $(grep -c 'NA-JVM' "$H/$k$TAG.log")" >> "$H/run$TAG.out"
  grep -q -E "(passed|failed)" <(tail -n 1 "$H/$k$TAG.log") && ok=$((ok + 1))
done
[ "$ok" = 2 ]
