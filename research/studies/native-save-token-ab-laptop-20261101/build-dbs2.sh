#!/usr/bin/env bash
# REMOVE WHEN: the native-save-token-ab-laptop study (README, section "Second run, OUT=ab2") is finished and its verdict is posted on ArcadeData/arcadedb-python PR 194 and folded into DECISIONS.
# build-dbs2.sh: build the three databases of the study ($DBS/docs_small, docs_medium, graph; build_dbs.py) with the CI wheel of arm A of the second run (engine 26.10.2; re-pinned 2026-11-03 from main 52dec6f to 87ecaf0: the databases in place were built with the 52dec6f wheel, same engine release, and are kept, so this script refuses to run), then write $DBS/manifest.sha
# (file names + sizes of the three databases; prep.sh checks it before every study start). Untimed: MEASURE 0, light (4 GB isolate; the medium shape builds in slices of 5,000 records), cores 8-15. Refuses to run when all three .ok files exist.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env2.sh" || exit 1
X=$BASE/x/dbA
[ "$(sha256sum "$WHEEL_A" | cut -d' ' -f1)" = "$SHA_WHEEL_A" ] || { echo "wheel $WHEEL_A does not match $SHA_WHEEL_A: stop"; exit 1; }
[ ! -s "$DBS/docs_small.ok" ] || [ ! -s "$DBS/docs_medium.ok" ] || [ ! -s "$DBS/graph.ok" ] || { echo "all three databases exist in $DBS (delete them on purpose to rebuild)"; exit 1; }
rm -rf "$X" && mkdir -p "$X" "$DBS" && unzip -q "$WHEEL_A" -d "$X" || exit 1
rm -f "$DBS"/*.ok "$DBS/manifest.sha"
env -u ARCADEDB_NATIVE_LIB -u PYTHONPATH ARCADEDB_BACKEND=native ARCADEDB_NATIVE_ISOLATE_ARGS="-Xmx4g" PYTHONPATH="$X" \
  taskset -c "${CPUS:-8-15}" uv run --no-project --offline --python "$PYV" --with "numpy==$NP_" python "$H/build_dbs.py" "$DBS" || { echo "build_dbs.py failed"; exit 1; }
for d in docs_small docs_medium graph; do [ -s "$DBS/$d.ok" ] || { echo "no $DBS/$d.ok: stop"; exit 1; }; done
( cd "$DBS" && find docs_small docs_medium graph -type f -printf '%s %P\n' | sort | sha256sum | cut -d' ' -f1 ) > "$DBS/manifest.sha"
rm -rf "$X"
echo "databases built: $(cat "$DBS"/*.ok | tr '\n' ' ') manifest $(cat "$DBS/manifest.sha")"
du -sh "$DBS"/*
