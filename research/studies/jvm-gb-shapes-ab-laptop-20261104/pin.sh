#!/usr/bin/env bash
# REMOVE WHEN: the jvm-gb-shapes-ab-laptop-20261104 study is finished. pin.sh: the IDENTITY proof, read-only apart from copying wheel A to $BASE/dl/a once. Prints "identity ok" or exits 1. Untimed, no JVM, no database.
# Arm A: no build record in the wheel (see ../jvm-create-vertices-jarray-ab-laptop-20261104/README.md "Wheel identity"), so by content: (1) every arcadedb/**/*.py of wheel A except _version.py is byte-equal to `git show $MAIN_SHA:src/arcadedb/<path>`;
# (2) src/arcadedb and src/java of $MAIN_SHA and of $PR_BASE are identical; (3) the PR head differs from $PR_BASE in src/ by exactly the five files this PR touches (EXPECTED_SRC below).
# Arm B: wheel B (the branch's own CI wheel, dl/b) is the build of $PR_HEAD: (4) every arcadedb/**/*.py of wheel B except _version.py is byte-equal to `git show $PR_HEAD:src/<path>`; (5) its bridge jar has the new classes' markers (constant pool: VertexBatcher and EdgeBatcher reference DocumentBatcher) and wheel A's bridge jar has none;
# (6) both wheels carry the same engine jar set apart from the bridge jar, or the study overlays only the bridge jar anyway (prep.sh proves the trees differ in the three overlay files only). (7) once pinned.env exists, both wheels hash to it.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1
sha() { sha256sum "$1" 2> /dev/null | cut -d' ' -f1; }
gsha() { git -C "$PRREPO" show "$1:$2" 2> /dev/null | sha256sum | cut -d' ' -f1; }
EXPECTED_SRC="src/arcadedb/graph_batch.py
src/arcadedb/type_conversion.py
src/java/com/arcadedb/python/DocumentBatcher.java
src/java/com/arcadedb/python/EdgeBatcher.java
src/java/com/arcadedb/python/VertexBatcher.java"
[ -s "$WHEEL_SRC" ] || { echo "pin.sh: $WHEEL_SRC is missing: stop"; exit 1; }
if [ -z "$WHEEL_A" ]; then mkdir -p "$BASE/dl/a" && cp --update=none "$WHEEL_SRC" "$BASE/dl/a/" && WHEEL_A=$(ls "$BASE"/dl/a/arcadedb_jvm-*.whl | head -n 1); fi
[ "$(sha "$WHEEL_A")" = "$(sha "$WHEEL_SRC")" ] || { echo "pin.sh: $WHEEL_A is not a copy of $WHEEL_SRC: stop"; exit 1; }
[ -n "$WHEEL_B" ] && [ -s "$WHEEL_B" ] || { echo "pin.sh: no wheel in $BASE/dl/b: gh run download $BRANCH_RUN --repo ArcadeData/arcadedb-python (the JVM wheel artifact) into it first: stop"; exit 1; }
for c in "$MAIN_SHA" "$PR_BASE" "$PR_HEAD"; do git -C "$PRREPO" cat-file -e "$c^{commit}" 2> /dev/null || { echo "pin.sh: commit $c is not in $PRREPO: stop"; exit 1; }; done
T=$(mktemp -d "${TMPDIR:-/tmp}/pin-gbshapes-XXXXXX") || exit 1; trap 'rm -rf "$T"' EXIT
mkdir -p "$T/a" "$T/b"
unzip -q "$WHEEL_A" 'arcadedb/*.py' 'arcadedb/jars/arcadedb-python-bridge.jar' -d "$T/a" || { echo "pin.sh: unzip A failed"; exit 1; }
unzip -q "$WHEEL_B" 'arcadedb/*.py' 'arcadedb/jars/arcadedb-python-bridge.jar' -d "$T/b" || { echo "pin.sh: unzip B failed"; exit 1; }
cmp_py() { local dir=$1 ref=$2 n=0 bad=0 f; while IFS= read -r f; do [ "$f" = arcadedb/_version.py ] && continue; n=$((n + 1)); [ "$(sha "$dir/$f")" = "$(gsha "$ref" "src/$f")" ] || { echo "pin.sh: $f is not src/$f of $ref"; bad=$((bad + 1)); }; done < <(cd "$dir" && find arcadedb -name '*.py' | sort); [ "$n" -gt 20 ] && [ "$bad" = 0 ]; }
cmp_py "$T/a" "$MAIN_SHA" || { echo "pin.sh: wheel A is not the Python of $MAIN_SHA: stop"; exit 1; }
cmp_py "$T/b" "$PR_HEAD" || { echo "pin.sh: wheel B is not the Python of PR head $PR_HEAD (a CI run on another commit?): stop"; exit 1; }
git -C "$PRREPO" diff --quiet "$MAIN_SHA" "$PR_BASE" -- src/arcadedb src/java || { echo "pin.sh: src/arcadedb or src/java differs between $MAIN_SHA and the PR base $PR_BASE: stop"; exit 1; }
changed=$(git -C "$PRREPO" diff --name-only "$PR_BASE" "$PR_HEAD" -- src | sort)
[ "$changed" = "$(printf '%s\n' "$EXPECTED_SRC" | sort)" ] || { echo "pin.sh: the PR head changes other files under src/ than the five of PR 244: [$changed]: stop"; exit 1; }
marker() { unzip -p "$1" "$2" 2> /dev/null | grep -a -c "$3"; }
bridge_a="$T/a/arcadedb/jars/arcadedb-python-bridge.jar"; bridge_b="$T/b/arcadedb/jars/arcadedb-python-bridge.jar"
[ "$(marker "$bridge_b" com/arcadedb/python/VertexBatcher.class DocumentBatcher)" -ge 1 ] && [ "$(marker "$bridge_b" com/arcadedb/python/EdgeBatcher.class DocumentBatcher)" -ge 1 ] || { echo "pin.sh: wheel B's bridge jar lacks the PR's classes: stop"; exit 1; }
[ "$(marker "$bridge_a" com/arcadedb/python/VertexBatcher.class DocumentBatcher)" = 0 ] && [ "$(marker "$bridge_a" com/arcadedb/python/EdgeBatcher.class DocumentBatcher)" = 0 ] || { echo "pin.sh: wheel A's bridge jar already has the PR's markers: stop"; exit 1; }
if [ -s "$H/pinned.env" ]; then
  [ "$(sha "$WHEEL_A")" = "$SHA_WHEEL_A" ] && [ "$(sha "$WHEEL_B")" = "$SHA_WHEEL_B" ] || { echo "pin.sh: a wheel changed since the pin: stop"; exit 1; }
  [ "$(sha "$bridge_a")" = "$SHA_BRIDGE_A" ] && [ "$(sha "$bridge_b")" = "$SHA_BRIDGE_B" ] || { echo "pin.sh: a bridge jar differs from pinned.env: stop"; exit 1; }
fi
echo "identity ok: wheel A = Python of $MAIN_SHA; wheel B = Python of PR head $PR_HEAD with the new bridge classes; PR head changes under src/ only the five files of PR 244 against $PR_BASE; sha256 A $(sha "$WHEEL_A") B $(sha "$WHEEL_B")"
