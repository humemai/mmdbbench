#!/usr/bin/env bash
# REMOVE WHEN: the 2026-10-19 upstream sync (local merge 238b1b59ea, upstream a830b2114a) is pushed or dropped. Builds the wheel with
# the synced engine (CI jars of a830b2114a) and runs the bindings suite on cores 8-11; the 26.10.2 release wheel in dist/ is kept
# aside; it was put back by hand afterwards (dev wheel kept in ~/build-scratch/wheel-sync-a830b2114a), uv.lock restored and the root env re-synced.
set -u
R=$HOME/repos/humemai/arcadedb-embedded-python; B=$R/bindings/python; K=$HOME/build-scratch/wheel-26.10.2-keep; mkdir -p "$K"
cp -n "$B"/dist/arcadedb_embedded-26.10.2-*.whl "$K"/ && ls "$K"
cd "$B" && taskset -c 8-11 ./scripts/build.sh linux/amd64 3.12 "$HOME/build-scratch/jars-a830b2114a/arcadedb-lib" > "$(dirname "$0")/build.log" 2>&1; echo "build rc=$?"
ls -la "$B"/dist/
cd "$R" && taskset -c 8-11 uv run --no-group examples pytest bindings/python/tests -q -p no:cacheprovider > "$(dirname "$0")/pytest.log" 2>&1; echo "pytest rc=$?"; tail -3 "$(dirname "$0")/pytest.log"
echo SYNC-TEST-DONE
