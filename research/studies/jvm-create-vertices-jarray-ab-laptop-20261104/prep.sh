#!/usr/bin/env bash
# REMOVE WHEN: the jvm-create-vertices-jarray-ab-laptop-20261104 study is finished. prep.sh: unzip the main CI wheel (dl/a) into tree A, copy it to tree B and overlay ONLY src/arcadedb/$OVERLAY_FILE of the PR head (git show, pin.sh proves it is the file of the PR), then check that
# (1) pin.sh's identity proof holds, (2) tree A's file is main's and tree B's is the PR's (sha256 in pinned.env), (3) the engine jars (every jar of jars/, the bridge jar included) and the JRE are byte-identical in both trees (jars cannot differ: B is a copy of A),
# (4) the trees differ in nothing but that one file (__pycache__ and .pyc ignored), (5) the PR's file has is_vector_candidate accepting a JPype float[] and main's does not (grepped for the helper that exists only in the PR: _java_vector_types).
# PIN=1 bash prep.sh: first call, writes pinned.env ONCE (refuses to overwrite) and SHA256SUMS. Later calls check the wheel and trees against pinned.env. Prints "trees ok" or exits 1. Untimed, no JVM start, no database.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1
sha() { sha256sum "$1" 2> /dev/null | cut -d' ' -f1; }
th() { ( cd "$1" && find . -type f -not -name '*.pyc' -not -path '*/__pycache__/*' | sort | xargs sha256sum | sha256sum | cut -d' ' -f1 ); }
jars_sha() { ( cd "$1/arcadedb/jars" && ls | sort | xargs sha256sum | sha256sum | cut -d' ' -f1 ); }
jre_sha() { ( cd "$1/arcadedb" && find jre -type f | sort | xargs sha256sum | sha256sum | cut -d' ' -f1 ); }
rest() { ( cd "$1" && find . -type f -not -name '*.pyc' -not -path '*/__pycache__/*' -not -path "./arcadedb/$OVERLAY_FILE" | sort | xargs sha256sum | sha256sum | cut -d' ' -f1 ); }
bash "$H/pin.sh" || exit 1
WHEEL_A=$(ls "$BASE"/dl/a/arcadedb_jvm-*.whl | head -n 1)
mk() { rm -rf "$TREE_A" "$TREE_B"; mkdir -p "$TREE_A" && unzip -q "$WHEEL_A" -d "$TREE_A" && cp -a "$TREE_A" "$TREE_B" \
  && git -C "$PRREPO" show "$PR_HEAD:src/arcadedb/$OVERLAY_FILE" > "$TREE_B/arcadedb/$OVERLAY_FILE.new" && mv "$TREE_B/arcadedb/$OVERLAY_FILE.new" "$TREE_B/arcadedb/$OVERLAY_FILE"; }
if [ -s "$H/pinned.env" ]; then
  [ -z "${PIN:-}" ] || { echo "pinned.env exists: refusing to pin again (delete it on purpose to re-pin)"; exit 1; }
  [ "$(sha "$WHEEL_A")" = "$SHA_WHEEL_A" ] || { echo "the wheel changed since the pin: stop"; exit 1; }
  if [ "$(th "$TREE_A" 2> /dev/null)" != "$TREE_SHA_A" ] || [ "$(th "$TREE_B" 2> /dev/null)" != "$TREE_SHA_B" ]; then mk || exit 1; fi
  [ "$(th "$TREE_A")" = "$TREE_SHA_A" ] && [ "$(th "$TREE_B")" = "$TREE_SHA_B" ] || { echo "a tree does not match its pinned hash: stop"; exit 1; }
else
  [ "${PIN:-}" = 1 ] || { echo "no pinned.env: run PIN=1 bash prep.sh once"; exit 1; }
  mk || exit 1
  printf 'SHA_WHEEL_A=%s\nSHA_MAIN_FILE=%s\nSHA_PR_FILE=%s\nJARS_SHA=%s\nJRE_SHA=%s\nTREE_SHA_A=%s\nTREE_SHA_B=%s\n' "$(sha "$WHEEL_A")" "$(sha "$TREE_A/arcadedb/$OVERLAY_FILE")" "$(sha "$TREE_B/arcadedb/$OVERLAY_FILE")" "$(jars_sha "$TREE_A")" "$(jre_sha "$TREE_A")" "$(th "$TREE_A")" "$(th "$TREE_B")" > "$H/pinned.env.new" && mv -n "$H/pinned.env.new" "$H/pinned.env" || exit 1
  . "$H/pinned.env"; echo "pinned: $(tr '\n' ' ' < "$H/pinned.env")"
  ( cd "$H" && sha256sum env.sh pin.sh prep.sh py.sh run_one.sh run_ab.sh to_jsonl.py score.py bench.py dry.sh dry_report.py release.sh pinned.env > SHA256SUMS.new && mv SHA256SUMS.new SHA256SUMS && echo "SHA256SUMS: $(wc -l < SHA256SUMS) files" )
fi
[ "$(sha "$TREE_A/arcadedb/$OVERLAY_FILE")" = "$SHA_MAIN_FILE" ] || { echo "tree A $OVERLAY_FILE is not main's pinned copy: stop"; exit 1; }
[ "$(sha "$TREE_B/arcadedb/$OVERLAY_FILE")" = "$SHA_PR_FILE" ] || { echo "tree B $OVERLAY_FILE is not the PR head's pinned copy: stop"; exit 1; }
[ "$SHA_MAIN_FILE" != "$SHA_PR_FILE" ] || { echo "tree A and tree B hold the same $OVERLAY_FILE: stop"; exit 1; }
[ "$(jars_sha "$TREE_A")" = "$JARS_SHA" ] && [ "$(jars_sha "$TREE_B")" = "$JARS_SHA" ] || { echo "the engine/bridge jars differ between the trees or from the pin: stop"; exit 1; }
[ "$(jre_sha "$TREE_A")" = "$JRE_SHA" ] && [ "$(jre_sha "$TREE_B")" = "$JRE_SHA" ] || { echo "the JRE differs between the trees or from the pin: stop"; exit 1; }
[ "$(rest "$TREE_A")" = "$(rest "$TREE_B")" ] || { echo "tree A and tree B differ in more than $OVERLAY_FILE: stop"; exit 1; }
[ "$(grep -c '_java_vector_types' "$TREE_B/arcadedb/$OVERLAY_FILE")" -ge 1 ] && [ "$(grep -c '_java_vector_types' "$TREE_A/arcadedb/$OVERLAY_FILE")" = 0 ] || { echo "the JPype-array candidate test is not in B only: stop"; exit 1; }
echo "trees ok (A $TREE_SHA_A, B $TREE_SHA_B; jars $JARS_SHA)"
