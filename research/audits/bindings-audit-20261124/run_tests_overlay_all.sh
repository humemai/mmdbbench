#!/usr/bin/env bash
# run_tests_overlay.sh <jvm|native> <tests...> : run tests of the worktree against an unpacked wheel with the worktree's src/arcadedb/*.py laid over it
# Usage: bash run_tests_overlay.sh jvm tests/test_auto_transaction_default.py
set -u
which="$1"
shift
W=$BUILD_SCRATCH/audit-20261124-wheels
WT=$BUILD_SCRATCH/adbpy-auto-tx
OV="$W/ov-$which"
rm -rf "$OV"
mkdir -p "$OV"
cp -a "$W/x-$which/arcadedb" "$OV/arcadedb"
# overlay the python files this change touches (the wheel's jars, jre and native library stay). The native wheel build rewrites the
# other modules, so only the three native modules go over it; the JVM wheel takes every changed file.
if [ "$which" = jvm ]; then
    files="aio.py core.py server.py _native/database.py _native/server.py _native/records.py"
else
    files="_native/database.py _native/server.py _native/records.py"
fi
for f in $files; do
    cp "$WT/src/arcadedb/$f" "$OV/arcadedb/$f"
done
WHEEL="$(ls "$W/$which"/*.whl | head -1)"
if [ "$which" = jvm ]; then
    deps=(--with "$WHEEL[test]")
else
    # the dependency list of test-native.yml (the native wheel has no test extra)
    deps=(--with "$WHEEL" --with pytest --with numpy --with requests --with jpype1 --with pyarrow --with polars --with pandas --with duckdb --with networkx --with "psycopg[binary]" --with adbc-driver-postgresql --with redis --with neo4j --with ladybug)
fi
cd "$WT" || exit 1
PYTHONPATH="$OV:$WT" nice -n 19 uv run --no-project --python 3.12 "${deps[@]}" python -m pytest -p no:cacheprovider -q -rf "$@"
