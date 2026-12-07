#!/usr/bin/env bash
# REMOVE WHEN: the find-nearest-load-k-ab-laptop study is finished. wheels.sh A|B: build ONE arm's JVM wheel from a `git archive` of the arm's commit with the repo's own scripts/build.sh (the CI call: `./scripts/build.sh linux/amd64 3.12 src/arcadedb/jars`),
# using the SAME engine jars for both arms (artifact arcadedb-jars of CI run $RUN_JARS), unzip it into $BASE/x/<arm>, and pin its sha256 and tree hash in env.sh (then pin_sums.sh). Ordered lane (MEASURE-QUEUE.txt, MEASURE 0, quiet_build); docker runs the build, so NEED_GB covers it.
# A CI wheel of the PR head does not exist (its PR run uploaded no artifacts), which is why BOTH arms are built here with one toolchain. Idempotent: an arm whose pin is set and whose wheel still matches is left alone.
set -eu
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"; X=${1:?A or B}
case $X in A) SHA=$SHA_BASE; CUR=$SHA_WHEEL_A;; B) SHA=$SHA_HEAD; CUR=$SHA_WHEEL_B;; *) echo "arm A|B" >&2; exit 2;; esac
th() { ( cd "$1" && find . -type f -not -name '*.pyc' -not -path '*/__pycache__/*' | sort | xargs sha256sum | sha256sum | cut -d' ' -f1 ); }
mkdir -p "$BASE/wheels/$X" "$BASE/x"
W=$(ls "$BASE/wheels/$X"/*.whl 2> /dev/null | head -1 || true)
if [ -n "$CUR" ] && [ -n "$W" ] && [ "$(sha256sum "$W" | cut -d' ' -f1)" = "$CUR" ]; then echo "wheel $X already built and pinned: $W"; exit 0; fi
git -C "$REPO" cat-file -e "$SHA^{commit}" 2> /dev/null || git -C "$REPO" fetch -q origin "$SHA" pull/51/head:pr51 || { echo "cannot get $SHA"; exit 1; }
SRC=$BASE/src-$X; rm -rf "$SRC"; mkdir -p "$SRC"; git -C "$REPO" archive "$SHA" | tar -x -C "$SRC"
JARS=$BASE/jars; if [ ! -d "$JARS" ] || [ -z "$(ls "$JARS" 2> /dev/null)" ]; then mkdir -p "$JARS"; gh run download "$RUN_JARS" -R ArcadeData/arcadedb-python -n arcadedb-jars -D "$JARS" || { echo "jars download failed"; exit 1; }; fi
mkdir -p "$SRC/src/arcadedb/jars"; cp -a "$JARS"/. "$SRC/src/arcadedb/jars/"
( cd "$SRC" && bash scripts/build.sh linux/amd64 "$PYV" src/arcadedb/jars ) || { echo "build.sh failed for $X"; exit 1; }
NEW=$(ls -t "$SRC"/dist/*.whl | head -1); [ -n "$NEW" ] || { echo "no wheel in $SRC/dist"; exit 1; }
rm -f "$BASE/wheels/$X"/*.whl; cp "$NEW" "$BASE/wheels/$X/"; W=$BASE/wheels/$X/$(basename "$NEW"); S=$(sha256sum "$W" | cut -d' ' -f1)
rm -rf "$BASE/x/$X"; mkdir -p "$BASE/x/$X"; unzip -q "$W" -d "$BASE/x/$X"; T=$(th "$BASE/x/$X")
sed -i "s|^WHEEL_${X}_NAME=.*|WHEEL_${X}_NAME=$(basename "$W")|; s|^SHA_WHEEL_${X}=.*|SHA_WHEEL_${X}=$S|; s|^WANT_TREE_${X}=.*|WANT_TREE_${X}=$T|" "$H/env.sh"
echo "arm $X: $(basename "$W") sha256 $S tree $T (commit $SHA)"; bash "$H/pin_sums.sh"
