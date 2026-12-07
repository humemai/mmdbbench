#!/usr/bin/env bash
# REMOVE WHEN: the jvm-reader-crossings-ab-laptop-20261104 study is finished. pin.sh: the IDENTITY proof, read-only. Prints "identity ok" or exits 1. Untimed, no JVM, no database. Needs the two wheels (fetch.sh).
# The wheels carry no build record (dist-info has METADATA, WHEEL, RECORD, top_level only), so "built from commit X" is proved by content:
#  (1) every arcadedb/**/*.py of wheel A except the generated _version.py is byte-equal to `git show $MAIN_SHA:src/arcadedb/<path>`, and of wheel B to `git show $PR_HEAD:src/arcadedb/<path>`;
#  (2) the PR head differs from main under src/ in exactly the four files EXPECT_CHANGED (the Python readers, the new Java class, TypedRows' two visibility edits): nothing else ships;
#  (3) the bridge jar of B holds com/arcadedb/python/ReaderCalls.class and the one of A does not;
#  (4) the wheels hash to the values in pinned.env once it exists.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1
EXPECT_CHANGED="src/arcadedb/graph.py src/arcadedb/results.py src/java/com/arcadedb/python/ReaderCalls.java src/java/com/arcadedb/python/TypedRows.java"
sha() { sha256sum "$1" 2> /dev/null | cut -d' ' -f1; }
gsha() { git -C "$PRREPO" show "$1:$2" 2> /dev/null | sha256sum | cut -d' ' -f1; }
[ -s "$WHEEL_A" ] && [ -s "$WHEEL_B" ] || { echo "pin.sh: a wheel is missing (run fetch.sh): stop"; exit 1; }
for c in "$MAIN_SHA" "$PR_HEAD"; do git -C "$PRREPO" cat-file -e "$c^{commit}" 2> /dev/null || { echo "pin.sh: commit $c is not in $PRREPO: stop"; exit 1; }; done
T=$(mktemp -d "${TMPDIR:-/tmp}/pin-readers-XXXXXX") || exit 1; trap 'rm -rf "$T"' EXIT
mkdir "$T/a" "$T/b"; unzip -q "$WHEEL_A" 'arcadedb/*.py' 'arcadedb/jars/arcadedb-python-bridge.jar' -d "$T/a" && unzip -q "$WHEEL_B" 'arcadedb/*.py' 'arcadedb/jars/arcadedb-python-bridge.jar' -d "$T/b" || { echo "pin.sh: unzip failed"; exit 1; }
check_py() { local dir=$1 commit=$2 n=0 bad=0 f
  while IFS= read -r f; do
    [ "$f" = arcadedb/_version.py ] && continue
    n=$((n + 1)); [ "$(sha "$dir/$f")" = "$(gsha "$commit" "src/$f")" ] || { echo "pin.sh: $f of the wheel is not src/$f of $commit"; bad=$((bad + 1)); }
  done < <(cd "$dir" && find arcadedb -name '*.py' | sort)
  [ "$n" -gt 20 ] && [ "$bad" = 0 ] || { echo "pin.sh: $bad of $n Python files differ from $commit (or too few files): stop"; return 1; }
  echo "$n"; }
na=$(check_py "$T/a" "$MAIN_SHA") || { echo "$na"; exit 1; }; nb=$(check_py "$T/b" "$PR_HEAD") || { echo "$nb"; exit 1; }
changed=$(git -C "$PRREPO" diff --name-only "$MAIN_SHA" "$PR_HEAD" -- src | sort | tr '\n' ' ' | sed 's/ $//'); want=$(printf '%s\n' $EXPECT_CHANGED | sort | tr '\n' ' ' | sed 's/ $//')
[ "$changed" = "$want" ] || { echo "pin.sh: the PR head changes under src/: [$changed], expected [$want]: stop"; exit 1; }
ca=$(unzip -l "$T/a/arcadedb/jars/arcadedb-python-bridge.jar" | grep -c 'com/arcadedb/python/ReaderCalls.class'); cb=$(unzip -l "$T/b/arcadedb/jars/arcadedb-python-bridge.jar" | grep -c 'com/arcadedb/python/ReaderCalls.class')
[ "$ca" = 0 ] && [ "$cb" = 1 ] || { echo "pin.sh: ReaderCalls.class is in the bridge jar of A ($ca) and B ($cb), expected 0 and 1: stop"; exit 1; }
if [ -s "$H/pinned.env" ]; then
  [ "$(sha "$WHEEL_A")" = "$SHA_WHEEL_A" ] && [ "$(sha "$WHEEL_B")" = "$SHA_WHEEL_B" ] || { echo "pin.sh: a wheel changed since the pin: stop"; exit 1; }
fi
echo "identity ok: $na Python files of wheel A are byte-equal to main $MAIN_SHA, $nb of wheel B to PR head $PR_HEAD; the PR changes under src/ only: $want; ReaderCalls.class in B's bridge jar only; wheel A sha256 $(sha "$WHEEL_A"), wheel B $(sha "$WHEEL_B")"
