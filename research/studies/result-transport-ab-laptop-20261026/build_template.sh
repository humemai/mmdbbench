#!/usr/bin/env bash
# REMOVE WHEN: the result-transport-ab-laptop study is finished. build_template.sh WIDTH: build $TMPL/WIDTH/db (RT_ROWS documents, tmpl_build.py, UNTIMED, once) on the pinned NATIVE wheel tree, then write $TMPL/WIDTH.sha256 (hash of the database directory).
# Low priority on cores $BUILD_CPUS (default 14,15), never on the timed cores 6,7. The databases are read-only after this: every run copies one (run_one.sh).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1; WL=$1; BUILD_CPUS=${BUILD_CPUS:-14,15}
[ "$BUILD_CPUS" = 6,7 ] && { echo "build_template.sh: not on the timed cores"; exit 4; }
th() { ( cd "$1" && find . -type f | sort | xargs -d '\n' sha256sum | sha256sum | cut -d' ' -f1 ); }
tmp=$TMPL/$WL.building; rm -rf "$tmp"; mkdir -p "$tmp"
env -u ARCADEDB_BACKEND -u ARCADEDB_NATIVE_LIB -u PYTHONPATH ARCADEDB_NATIVE_ISOLATE_ARGS="$ISOLATE_ARGS" PYTHONPATH="$TREE_N" RT_ROWS="$RT_ROWS" \
  taskset -c "$BUILD_CPUS" nice -n 10 uv run --no-project --offline --python "$PYV" --with "numpy==$NP" python "$H/tmpl_build.py" "$WL" "$tmp/db" "$RT_ROWS" 2>&1 < /dev/null | tail -n 4 | tee "$tmp.log"
grep -q "^TEMPLATE ok" "$tmp.log" || { echo "template $WL failed"; exit 1; }
rm -rf "$TMPL/$WL"; mv "$tmp" "$TMPL/$WL" && th "$TMPL/$WL/db" > "$TMPL/$WL.sha256" && mv "$tmp.log" "$TMPL/$WL.build.log"; echo "template $WL ok $(cat "$TMPL/$WL.sha256") $(du -sm "$TMPL/$WL/db" | cut -f1) MB"
