#!/usr/bin/env bash
# REMOVE WHEN: the find-nearest-optin-ab-laptop-20261104 study is finished. pin_overlays.sh (untimed, file operations only; nothing starts an engine or imports the wheel): proves and writes the pins of this study.
#  - the wheel (WHEEL_A: the file of ../find-nearest-native-ab-laptop-20261103, read only) has the sha256 and libarcadedb.so pinned in env.sh, its three files equal MAINFILES, its _build_info.py SOURCE_COMMIT is the PINS repo commit, and wheelize.py turns main's three src files at that commit into the wheel's own copies;
#  - the overlay files are re-extracted from the PR heads of PINS with `git show <head>:src/arcadedb/<file>` (WITH the colon), piped through wheelize.py, compiled with compile(src, name, "exec"), checked for the symbol the change adds (include_vector in vector.py and schema_objects.py, _wrap_partial in records.py), and equal to OVERLAYS in env.sh;
#  - the NEW head of #204 differs from the head of #203 in exactly the three files of overlay b (git diff --name-only), so B = A plus that change and nothing else;
#  - then `PIN=1 TREES_ONLY=1 prep.sh` (builds the trees W, A, B once, writes pinned.env once) and pin_sums.sh (SHA256SUMS).
set -eu
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"
REPO=${PIN_REPO:-$HOME/repos/humemai/arcadedb-python}
[ -n "$WHEEL_A" ] || { echo "pin_overlays.sh: no wheel in $WHEELBASE/wheels/main"; exit 1; }
SHA=$(sha256sum "$WHEEL_A" | cut -d' ' -f1); [ "$SHA" = "$SHA_WHEEL_A" ] || { echo "pin_overlays.sh: wheel sha256 $SHA is not SHA_WHEEL_A"; exit 1; }
mkdir -p "$BASE"; X=$(mktemp -d "$BASE/tmp.XXXXXX"); unzip -q "$WHEEL_A" -d "$X"
fail() { echo "pin_overlays.sh: $*"; rm -rf "${X:?}"; exit 1; }
[ "$(sha256sum "$X/arcadedb/_native/libarcadedb.so" | cut -d' ' -f1)" = "$SO_SHA" ] || fail "the wheel's libarcadedb.so is not SO_SHA"
while read -r f h; do [ "$(sha256sum "$X/arcadedb/$f" | cut -d' ' -f1)" = "$h" ] || fail "the wheel's $f is not the pinned copy (MAINFILES)"; done <<< "$MAINFILES"
MAIN=$(awk '$1=="repo"{print $3}' "$H/PINS"); [ -n "$MAIN" ] || fail "no repo line in PINS"
grep -q "^SOURCE_COMMIT = \"$MAIN" "$X/arcadedb/_build_info.py" || fail "the wheel's SOURCE_COMMIT is not the PINS repo commit $MAIN"
while read -r f h; do [ "$(git -C "$REPO" show "${MAIN}:src/arcadedb/$f" | python3 -I "$H/wheelize.py" | sha256sum | cut -d' ' -f1)" = "$h" ] || fail "wheelize.py does not turn main's $f at $MAIN into the wheel's copy"; done <<< "$MAINFILES"
HEAD_A=$(awk '$1=="pr" && $2=="ArcadeData/arcadedb-python#203"{print $4}' "$H/PINS"); HEAD_B=$(awk '$1=="pr" && $2=="ArcadeData/arcadedb-python#204"{print $4}' "$H/PINS")
[ -n "$HEAD_A" ] && [ -n "$HEAD_B" ] || fail "PINS lacks a pr line for #203 or #204"
while read -r o f h; do
  case $o in a) head=$HEAD_A;; b) head=$HEAD_B;; *) fail "overlay $o";; esac
  mkdir -p "$BASE/src/$o/$(dirname "$f")"
  git -C "$REPO" show "${head}:src/arcadedb/$f" | python3 -I "$H/wheelize.py" > "$BASE/src/$o/$f.new" || fail "git show ${head}:src/arcadedb/$f failed in $REPO"
  python3 -I -c "import sys; p = sys.argv[1]; compile(open(p).read(), p, 'exec')" "$BASE/src/$o/$f.new" || fail "overlay $o $f does not compile"
  [ "$(sha256sum "$BASE/src/$o/$f.new" | cut -d' ' -f1)" = "$h" ] || fail "overlay $o $f from head $head does not match OVERLAYS in env.sh"
  mv "$BASE/src/$o/$f.new" "$BASE/src/$o/$f"
done <<< "$OVERLAYS"
grep -q 'include_vector' "$BASE/src/b/vector.py" && grep -q 'include_vector' "$BASE/src/b/_native/schema_objects.py" && grep -q '_wrap_partial' "$BASE/src/b/_native/records.py" || fail "overlay b lacks a symbol of PR #204's change (include_vector, _wrap_partial)"
! grep -q 'include_vector' "$BASE/src/a/_native/schema_objects.py" || fail "overlay a (PR #203) already has include_vector"
want=$(grep '^b ' <<< "$OVERLAYS" | awk '{print "src/arcadedb/" $2}' | sort | tr '\n' ' ')
got=$(git -C "$REPO" diff --name-only "$HEAD_A" "$HEAD_B" -- src | sort | tr '\n' ' ')
[ "$want" = "$got" ] || fail "the #204 head differs from the #203 head in [$got], overlay b is [$want]"
rm -rf "${X:?}"
if [ -s "$H/pinned.env" ]; then TREES_ONLY=1 bash "$H/prep.sh"; else PIN=1 TREES_ONLY=1 bash "$H/prep.sh"; fi
bash "$H/pin_sums.sh"
echo "pinned: wheel $SHA, libarcadedb.so $SO_SHA, overlays a (#203 $HEAD_A) and b (#204 $HEAD_B)."
