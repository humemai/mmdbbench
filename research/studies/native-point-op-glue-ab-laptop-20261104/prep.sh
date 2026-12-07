#!/usr/bin/env bash
# REMOVE WHEN: the native-point-op-glue-ab-laptop-20261104 study is finished and its verdict is posted on ArcadeData/arcadedb-python PR 230. prep.sh: check the main CI wheel (wheel.env) and PR 230's database.py against their pinned sha256, build the two trees once (A = the unzipped wheel, B = a copy of A with ONLY _native/database.py and codec.py replaced (database.py, codec.py, records.py); tree hashes in pinned.env),
# check libarcadedb.so is the same file in both and database.py and codec.py differ, then run the stored-value differential (kinds_probe.py: untagged shapes, tagged kinds, multi-batch, vectors, links; arm A vs arm B; untimed, cores $DIFF_CPUS default 14,15) unless its stamp already matches these trees. Prints "trees ok" or exits 1.
# PIN=1 bash prep.sh: the first call, writes pinned.env ONCE (pin.sh calls it with TREES_ONLY=1). TREES_ONLY=1: stop after the tree checks (no differential).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1
sha() { sha256sum "$1" 2> /dev/null | cut -d' ' -f1; }
th() { ( cd "$1" && find . -type f -not -name '*.pyc' -not -path '*/__pycache__/*' | sort | xargs sha256sum | sha256sum | cut -d' ' -f1 ); }
unz() { rm -rf "$2"; mkdir -p "$2" && unzip -q "$1" -d "$2"; }
mkB() { rm -rf "$TREE_B"; mkdir -p "$(dirname "$TREE_B")" && cp -a "$TREE_A" "$TREE_B" && find "$TREE_B" -name __pycache__ -prune -exec rm -rf {} + && cp "$DATABASE_B_FILE" "$TREE_B/arcadedb/_native/database.py" && cp "$CODEC_B_FILE" "$TREE_B/arcadedb/_native/codec.py" && cp "$RECORDS_B_FILE" "$TREE_B/arcadedb/_native/records.py"; }
[ -n "${WHEEL_A:-}" ] || { echo "no wheel.env: run pin.sh WHEEL MAIN_SHA CI_RUN first (the main CI wheel is not downloaded and pinned yet)"; exit 1; }
[ "$(sha "$WHEEL_A")" = "$SHA_WHEEL_A" ] || { echo "wheel $WHEEL_A does not match $SHA_WHEEL_A: stop"; exit 1; }
[ "$(sha "$DATABASE_B_FILE")" = "$DATABASE_B" ] || { echo "$DATABASE_B_FILE does not match $DATABASE_B: stop"; exit 1; }
[ "$(sha "$CODEC_B_FILE")" = "$CODEC_B" ] || { echo "$CODEC_B_FILE does not match $CODEC_B: stop"; exit 1; }
[ "$(sha "$RECORDS_B_FILE")" = "$RECORDS_B" ] || { echo "$RECORDS_B_FILE does not match $RECORDS_B: stop"; exit 1; }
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
[ "$(sha "$TREE_A/arcadedb/_native/database.py")" = "$DATABASE_A" ] && [ "$(sha "$TREE_A/arcadedb/_native/codec.py")" = "$CODEC_A" ] && [ "$(sha "$TREE_A/arcadedb/_native/records.py")" = "$RECORDS_A" ] || { echo "tree A database.py, codec.py or records.py is not the wheel's (main): stop"; exit 1; }
[ "$(sha "$TREE_B/arcadedb/_native/database.py")" = "$DATABASE_B" ] && [ "$(sha "$TREE_B/arcadedb/_native/codec.py")" = "$CODEC_B" ] && [ "$(sha "$TREE_B/arcadedb/_native/records.py")" = "$RECORDS_B" ] || { echo "tree B database.py, codec.py or records.py is not $LABEL_B: stop"; exit 1; }
[ "$DATABASE_A" != "$DATABASE_B" ] && [ "$CODEC_A" != "$CODEC_B" ] && [ "$RECORDS_A" != "$RECORDS_B" ] || { echo "database.py, codec.py or records.py is the same in A and B: stop"; exit 1; }
[ "$(sha "$TREE_A/arcadedb/_native/libarcadedb.so")" = "$SO_SHA" ] && [ "$(sha "$TREE_B/arcadedb/_native/libarcadedb.so")" = "$SO_SHA" ] || { echo "libarcadedb.so is not the pinned file in both trees: stop"; exit 1; }
# the two trees differ in database.py and nothing else (file list and every other file's hash)
same() { ( cd "$1" && find . -type f -not -name '*.pyc' -not -path '*/__pycache__/*' -not -path './arcadedb/_native/database.py' -not -path './arcadedb/_native/codec.py' -not -path './arcadedb/_native/records.py' | sort | xargs sha256sum | sha256sum ); }
[ "$(same "$TREE_A")" = "$(same "$TREE_B")" ] || { echo "tree A and tree B differ in more than database.py, codec.py and records.py: stop"; exit 1; }
[ -z "${TREES_ONLY:-}" ] || { echo "trees ok (A $TREE_SHA_A, B $TREE_SHA_B; so $SO_SHA; database A $DATABASE_A, B $DATABASE_B)"; exit 0; }
# the output differential: the same point operations on arm A (main) and arm B (PR 230), untimed (pa_ab.py probe: results, rids, types, properties, error texts); the two outputs must be byte-identical
STAMP="$BASE/diff.ok"; WANT="$TREE_SHA_A $TREE_SHA_B $(sha "$H/pa_ab.py")"
if [ "$(cat "$STAMP" 2> /dev/null)" != "$WANT" ]; then
  mkdir -p "$WORK/diff"; DC=${DIFF_CPUS:-14,15}
  for arm in A B; do
    T=$TREE_A; [ $arm = B ] && T=$TREE_B
    env -u ARCADEDB_NATIVE_LIB -u PYTHONPATH ARCADEDB_BACKEND=native ARCADEDB_NATIVE_ISOLATE_ARGS="$ISOLATE_ARGS" PYTHONPATH="$T" BENCH_WORK="$WORK/diff/$arm" PA_N=2000 \
      taskset -c "$DC" uv run --no-project --offline --python "$PYV" --with "numpy==$NP_" python "$H/pa_ab.py" probe 2>&1 < /dev/null | grep -a -E '^(DIFF|INFO )|^Traceback|Error' > "$WORK/diff/$arm.out"
  done
  [ "$(grep -a -c '^DIFF ' "$WORK/diff/A.out")" -ge 100 ] || { echo "the probe printed fewer than 100 DIFF lines on arm A: stop (see $WORK/diff)"; exit 1; }
  grep -a '^DIFF ' "$WORK/diff/A.out" > "$WORK/diff/A.diff"; grep -a '^DIFF ' "$WORK/diff/B.out" > "$WORK/diff/B.diff"
  cmp -s "$WORK/diff/A.diff" "$WORK/diff/B.diff" || { echo "the output differential failed: B ships nowhere (diff $WORK/diff/A.diff $WORK/diff/B.diff)"; exit 1; }
  printf '%s' "$WANT" > "$STAMP"
fi
echo "trees ok (A $TREE_SHA_A, B $TREE_SHA_B; differential passed: $(grep -a -c '^DIFF ' "$WORK/diff/A.diff" 2> /dev/null || echo stamped) lines)"
