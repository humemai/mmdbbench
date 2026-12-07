#!/usr/bin/env bash
# run_tests.sh TREE [FILES...]: the worktree's tests against one wheel tree (python files of the worktree in front of the candidate jars), for quiet_build.
# The default list is the new file plus the existing insert_arrow / insert_columns / vertex-load / dataframe / ingest-integrity tests. REMOVE WHEN: the fix is merged.
set -u
TREE=${1:?tree}; shift
WT=$HOME/build-scratch/wt-vecconv
[ "$#" -gt 0 ] || set -- tests/test_arrow_vector_column_jvm.py tests/test_vertex_load_columnar.py tests/test_vertex_load_review_fixes.py tests/test_dataframe_ingest.py \
  tests/test_insert_columns.py tests/test_insert_columns_string_blob.py tests/test_vertex_vector_loads.py tests/test_float_vector_bulk.py tests/test_bulk_insert.py \
  tests/test_ingest_integrity.py tests/test_jvm_ingest_integrity_faults.py tests/test_column_frames.py
cd "$WT" || exit 1
env -u ARCADEDB_NATIVE_LIB -u ARCADEDB_BACKEND PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$TREE" \
  uv run --no-project --python 3.12 --with pytest --with numpy==2.5.4 --with pyarrow==26.0.0 --with pandas==3.1.0 --with JPype1==1.7.1 --with polars --with requests \
  python -m pytest -p no:cacheprovider -q -rs --tb=short "$@" < /dev/null
