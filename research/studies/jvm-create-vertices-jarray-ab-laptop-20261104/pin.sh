#!/usr/bin/env bash
# REMOVE WHEN: the jvm-create-vertices-jarray-ab-laptop-20261104 study is finished. pin.sh: the IDENTITY proof, read-only apart from copying the wheel to $BASE/dl/a once. Prints "identity ok" or exits 1. Untimed, no JVM, no database.
# The wheel carries NO build record (dist-info has METADATA, WHEEL, RECORD, top_level only; _version.py holds the engine version), so "built from main 413f54ffe1" is proved by content, not by a stamp:
#  (1) every arcadedb/**/*.py of the wheel except the generated _version.py is byte-equal to `git show $MAIN_SHA:src/arcadedb/<same path>` (so the Python of the wheel IS main 413f54ffe1; the jars are the CI image's and are shared by both arms anyway);
#  (2) src/arcadedb and src/java of $MAIN_SHA and of $PR_BASE (the main the PR branch was cut from) are identical, so the PR's diff against its base is a diff against the wheel's Python;
#  (3) the PR head differs from its base in src/ by exactly src/arcadedb/$OVERLAY_FILE (nothing else ships), and the overlay file is read from $PR_HEAD with git show (never from a working tree);
#  (4) the wheel and the two Python files hash to the values in pinned.env once it exists.
# The CI run that made the file is NOT proved: the zip entries are stamped 13:41 on 2026-11-03, the push run 41646452646 on 413f54ffe1 started 13:40:34Z, the workflow_dispatch run 41647422811 (the wheel of ../jvm-readpath-glue-ab-laptop-20261103, a different file) at 13:46:58Z: the push run is the likely source (README, Wheel identity).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1
sha() { sha256sum "$1" 2> /dev/null | cut -d' ' -f1; }
gsha() { git -C "$PRREPO" show "$1:$2" 2> /dev/null | sha256sum | cut -d' ' -f1; }
[ -s "$WHEEL_SRC" ] || { echo "pin.sh: $WHEEL_SRC is missing: stop"; exit 1; }
if [ -z "$WHEEL_A" ]; then mkdir -p "$BASE/dl/a" && cp --update=none "$WHEEL_SRC" "$BASE/dl/a/" && WHEEL_A=$(ls "$BASE"/dl/a/arcadedb_jvm-*.whl | head -n 1); fi
[ "$(sha "$WHEEL_A")" = "$(sha "$WHEEL_SRC")" ] || { echo "pin.sh: $WHEEL_A is not a copy of $WHEEL_SRC: stop"; exit 1; }
for c in "$MAIN_SHA" "$PR_BASE" "$PR_HEAD"; do git -C "$PRREPO" cat-file -e "$c^{commit}" 2> /dev/null || { echo "pin.sh: commit $c is not in $PRREPO: stop"; exit 1; }; done
T=$(mktemp -d "${TMPDIR:-/tmp}/pin-jarray-XXXXXX") || exit 1; trap 'rm -rf "$T"' EXIT
unzip -q "$WHEEL_A" 'arcadedb/*.py' -d "$T" || { echo "pin.sh: unzip failed"; exit 1; }
n=0; bad=0
while IFS= read -r f; do
  [ "$f" = arcadedb/_version.py ] && continue
  n=$((n + 1)); [ "$(sha "$T/$f")" = "$(gsha "$MAIN_SHA" "src/$f")" ] || { echo "pin.sh: $f of the wheel is not src/$f of $MAIN_SHA"; bad=$((bad + 1)); }
done < <(cd "$T" && find arcadedb -name '*.py' | sort)
[ "$n" -gt 20 ] && [ "$bad" = 0 ] || { echo "pin.sh: $bad of $n Python files differ from $MAIN_SHA (or too few files): the wheel was not built from that commit: stop"; exit 1; }
git -C "$PRREPO" diff --quiet "$MAIN_SHA" "$PR_BASE" -- src/arcadedb src/java || { echo "pin.sh: src/arcadedb or src/java differs between $MAIN_SHA and the PR base $PR_BASE: stop"; exit 1; }
changed=$(git -C "$PRREPO" diff --name-only "$PR_BASE" "$PR_HEAD" -- src)
[ "$changed" = "src/arcadedb/$OVERLAY_FILE" ] || { echo "pin.sh: the PR head changes under src/: [$changed], not only src/arcadedb/$OVERLAY_FILE: stop"; exit 1; }
[ "$(gsha "$PR_BASE" "src/arcadedb/$OVERLAY_FILE")" = "$(sha "$T/arcadedb/$OVERLAY_FILE")" ] || { echo "pin.sh: the wheel's $OVERLAY_FILE is not the PR base's: stop"; exit 1; }
if [ -s "$H/pinned.env" ]; then
  [ "$(sha "$WHEEL_A")" = "$SHA_WHEEL_A" ] || { echo "pin.sh: the wheel changed since the pin: stop"; exit 1; }
  [ "$(sha "$T/arcadedb/$OVERLAY_FILE")" = "$SHA_MAIN_FILE" ] && [ "$(gsha "$PR_HEAD" "src/arcadedb/$OVERLAY_FILE")" = "$SHA_PR_FILE" ] || { echo "pin.sh: an overlay-file hash differs from pinned.env (PR head moved?): stop"; exit 1; }
fi
echo "identity ok: $n Python files of the wheel are byte-equal to $MAIN_SHA; PR head $PR_HEAD changes only src/arcadedb/$OVERLAY_FILE against $PR_BASE (same Python as the wheel); wheel sha256 $(sha "$WHEEL_A")"
