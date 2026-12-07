#!/usr/bin/env bash
# REMOVE WHEN: the native-streaming-ab-laptop-20261104 study is finished and its verdict is posted on ArcadeData/arcadedb-python PR 242. prep.sh: check the main CI wheel (wheel.env) and PR 242's database.py against their pinned sha256, build the two trees once (A = the unzipped wheel, B = a copy of A with ONLY _native/database.py replaced; tree hashes in pinned.env),
# check libarcadedb.so is the same file in both and database.py differs, build the template database ONCE on tree A (1M rows, hash in tmpl.env; this step runs the engine: only the release job calls it, never by hand on the laptop) and check it on every later call,
# then run the output differential (sb_ab.py diff: iter_json_batches against to_json_list at ten batch sizes on a 20,000-row database, arm A vs arm B; untimed, cores $DIFF_CPUS default 14,15) unless its stamp already matches these trees. Prints "trees ok" or exits 1.
# PIN=1 bash prep.sh: the first call, writes pinned.env ONCE (pin.sh calls it with TREES_ONLY=1). TREES_ONLY=1: stop after the tree checks (no template, no differential).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1
sha() { sha256sum "$1" 2> /dev/null | cut -d' ' -f1; }
th() { ( cd "$1" && find . -type f -not -name '*.pyc' -not -path '*/__pycache__/*' | sort | xargs sha256sum | sha256sum | cut -d' ' -f1 ); }
unz() { rm -rf "$2"; mkdir -p "$2" && unzip -q "$1" -d "$2"; }
mkB() { rm -rf "$TREE_B"; mkdir -p "$(dirname "$TREE_B")" && cp -a "$TREE_A" "$TREE_B" && find "$TREE_B" -name __pycache__ -prune -exec rm -rf {} + && cp "$DATABASE_B_FILE" "$TREE_B/arcadedb/_native/database.py"; }
[ -n "${WHEEL_A:-}" ] || { echo "no wheel.env: run pin.sh WHEEL WHEEL_COMMIT CI_RUN first (the main CI wheel is not pinned yet)"; exit 1; }
[ "$(sha "$WHEEL_A")" = "$SHA_WHEEL_A" ] || { echo "wheel $WHEEL_A does not match $SHA_WHEEL_A: stop"; exit 1; }
[ "$(sha "$DATABASE_B_FILE")" = "$DATABASE_B" ] || { echo "$DATABASE_B_FILE does not match $DATABASE_B: stop"; exit 1; }
if [ -s "$H/pinned.env" ]; then
  [ -z "${PIN:-}" ] || { echo "pinned.env exists: refusing to pin again (delete it on purpose to re-pin)"; exit 1; }
  if [ "$(th "$TREE_A" 2> /dev/null)" != "$TREE_SHA_A" ]; then
    unz "$WHEEL_A" "$TREE_A" || exit 1
    [ "$(th "$TREE_A")" = "$TREE_SHA_A" ] || { echo "tree A does not match the pinned hash $TREE_SHA_A: stop"; exit 1; }
  fi
  if [ "$(th "$TREE_B" 2> /dev/null)" != "$TREE_SHA_B" ]; then
    mkB || exit 1
    [ "$(th "$TREE_B")" = "$TREE_SHA_B" ] || { echo "tree B does not match the pinned hash $TREE_SHA_B: stop"; exit 1; }
  fi
else
  [ "${PIN:-}" = 1 ] || { echo "no pinned.env: run PIN=1 bash prep.sh once"; exit 1; }
  unz "$WHEEL_A" "$TREE_A" && mkB || exit 1
  printf 'TREE_SHA_A=%s\nTREE_SHA_B=%s\n' "$(th "$TREE_A")" "$(th "$TREE_B")" > "$H/pinned.env.new" && mv -n "$H/pinned.env.new" "$H/pinned.env" || exit 1
  . "$H/pinned.env"
  echo "pinned: $(tr '\n' ' ' < "$H/pinned.env")"
fi
[ "$(sha "$TREE_A/arcadedb/_native/database.py")" = "$DATABASE_A" ] || { echo "tree A database.py is not the wheel's (main): stop"; exit 1; }
[ "$(sha "$TREE_B/arcadedb/_native/database.py")" = "$DATABASE_B" ] || { echo "tree B database.py is not $LABEL_B: stop"; exit 1; }
[ "$DATABASE_A" != "$DATABASE_B" ] || { echo "database.py is the same in A and B: stop"; exit 1; }
[ "$(sha "$TREE_A/arcadedb/_native/libarcadedb.so")" = "$SO_SHA" ] && [ "$(sha "$TREE_B/arcadedb/_native/libarcadedb.so")" = "$SO_SHA" ] || { echo "libarcadedb.so is not the pinned file in both trees: stop"; exit 1; }
# the two trees differ in database.py and nothing else (file list and every other file's hash)
same() { ( cd "$1" && find . -type f -not -name '*.pyc' -not -path '*/__pycache__/*' -not -path './arcadedb/_native/database.py' | sort | xargs sha256sum | sha256sum ); }
[ "$(same "$TREE_A")" = "$(same "$TREE_B")" ] || { echo "tree A and tree B differ in more than database.py: stop"; exit 1; }
[ -z "${TREES_ONLY:-}" ] || { echo "trees ok (A $TREE_SHA_A, B $TREE_SHA_B; so $SO_SHA; database A $DATABASE_A, B $DATABASE_B)"; exit 0; }
# the template database: built once on tree A (the engine runs here), its directory hash pinned in tmpl.env, checked on every later call
DC=${DIFF_CPUS:-14,15}
runpy() { # TREE LOGFILTER... : sb_ab.py MODE ARGS on a tree, pinned to $DC, untimed
  local tree=$1; shift
  env -u ARCADEDB_NATIVE_LIB -u PYTHONPATH ARCADEDB_BACKEND=native ARCADEDB_NATIVE_ISOLATE_ARGS="$ISOLATE_ARGS" PYTHONPATH="$tree" BENCH_WORK="$WORK/diff" EXPECT_DATABASE_SHA="$EXPECT_SHA" SB_ROWS="$SB_ROWS" \
    taskset -c "$DC" uv run --no-project --offline --python "$PYV" --with "numpy==$NP_" python "$PROG" "$@" 2>&1 < /dev/null | grep -a -E '^(CHECK|INFO )|^Traceback|Error'
}
if [ ! -s "$H/tmpl.env" ]; then
  rm -rf "${TMPL:?}"; mkdir -p "$TMPL" "$WORK/diff"; EXPECT_SHA=$DATABASE_A
  runpy "$TREE_A" gen "$TMPL/db" "$SB_ROWS" > "$WORK/diff/gen.out"; grep -a -q '^CHECK ok gen' "$WORK/diff/gen.out" || { echo "building the template database failed (see $WORK/diff/gen.out)"; exit 1; }
  printf 'TMPL_SHA=%s\n' "$(th "$TMPL/db")" > "$H/tmpl.env.new" && mv -n "$H/tmpl.env.new" "$H/tmpl.env" || exit 1
  . "$H/tmpl.env"; echo "template built: rows $SB_ROWS sha $TMPL_SHA"
fi
[ "$(th "$TMPL/db" 2> /dev/null)" = "$TMPL_SHA" ] || { echo "template database $TMPL/db does not match the pinned $TMPL_SHA: stop (delete tmpl.env and the template on purpose to rebuild)"; exit 1; }
# the output differential: iter_json_batches against to_json_list at ten batch sizes, arm A vs arm B; the INFO lines (rows_sha, sizes_sha, ref_sha) must be identical and both CHECK ok
STAMP="$BASE/diff.ok"; WANT="$TREE_SHA_A $TREE_SHA_B $(sha "$PROG")"
if [ "$(cat "$STAMP" 2> /dev/null)" != "$WANT" ]; then
  mkdir -p "$WORK/diff"
  for arm in A B; do
    T=$TREE_A; EXPECT_SHA=$DATABASE_A; [ $arm = B ] && { T=$TREE_B; EXPECT_SHA=$DATABASE_B; }
    runpy "$T" diff "$arm" > "$WORK/diff/$arm.out"
    grep -a -q '^CHECK ok streaming' "$WORK/diff/$arm.out" || { echo "the differential on arm $arm failed (see $WORK/diff/$arm.out)"; exit 1; }
  done
  [ "$(grep -a '^INFO diff ' "$WORK/diff/A.out" | sha256sum)" = "$(grep -a '^INFO diff ' "$WORK/diff/B.out" | sha256sum)" ] && [ "$(grep -a -c '^INFO diff ' "$WORK/diff/B.out")" = 11 ] || { echo "the stored-row differential failed: B ships nowhere (see $WORK/diff)"; exit 1; }
  printf '%s' "$WANT" > "$STAMP"
fi
echo "trees ok (A $TREE_SHA_A, B $TREE_SHA_B; template $TMPL_SHA; differential passed: $(wc -c < "$STAMP") byte stamp)"
