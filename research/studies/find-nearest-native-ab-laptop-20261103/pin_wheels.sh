#!/usr/bin/env bash
# REMOVE WHEN: the find-nearest-native-ab-laptop-20261103 study is finished. pin_wheels.sh [WHEEL_DIR]: after the ONE main CI wheel is downloaded (README "Release plan" step 1; default dir $BASE/wheels/main, exactly one arcadedb-*.whl):
#  - checks the wheel name (`py3-none-manylinux_2_28_x86_64`), unzips it into a scratch dir and checks main's three files in it equal MAINFILES (so the overlays are main + the PR change) and that it holds libarcadedb.so;
#  - proves wheelize.py (the wheel build's jpype-stub rewrite) turns main's three src files at the PINS repo commit into the wheel's own files, and that the wheel's _build_info.py SOURCE_COMMIT is that commit;
#  - re-extracts the overlay files from the PR heads of PINS (git show <head>:src/arcadedb/<file> in ~/repos/humemai/arcadedb-python, piped through wheelize.py, into $BASE/src/<study>/) and checks them against OVERLAYS in env.sh (the shas pinned when the study was prepared);
#  - writes SHA_WHEEL_A and SO_SHA into env.sh through env.sh.new + `bash -n` + mv (refuses to replace a different, already pinned value), then `PIN=1 TREES_ONLY=1 prep.sh` (builds the three trees, writes pinned.env once) and pin_sums.sh.
# Nothing here starts a benchmark or imports the wheel.
set -eu
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"
WD=${1:-$BASE/wheels/main}; REPO=${PIN_REPO:-$HOME/repos/humemai/arcadedb-python}
n=$(ls "$WD"/*.whl 2> /dev/null | wc -l); [ "$n" = 1 ] || { echo "pin_wheels.sh: $WD holds $n wheels, need exactly 1"; exit 1; }
W=$(ls "$WD"/*.whl); case $(basename "$W") in arcadedb-*-py3-none-manylinux_2_28_x86_64.whl) ;; *) echo "pin_wheels.sh: $W is not an arcadedb py3-none manylinux_2_28 x86_64 wheel"; exit 1;; esac
SHA=$(sha256sum "$W" | cut -d' ' -f1)
mkdir -p "$BASE"; X=$(mktemp -d "$BASE/tmp.XXXXXX"); unzip -q "$W" -d "$X"
fail() { echo "pin_wheels.sh: $*"; rm -rf "${X:?}"; exit 1; }
[ -s "$X/arcadedb/_native/libarcadedb.so" ] || fail "the wheel has no arcadedb/_native/libarcadedb.so"
SO=$(sha256sum "$X/arcadedb/_native/libarcadedb.so" | cut -d' ' -f1)
while read -r f h; do [ "$(sha256sum "$X/arcadedb/$f" | cut -d' ' -f1)" = "$h" ] || fail "the wheel's $f is not the pinned copy (MAINFILES): the wheel was built from another main than the pinned one: re-merge the PR branches, re-pin"; done <<< "$MAINFILES"
MAIN=$(awk '$1=="repo"{print $3}' "$H/PINS"); [ -n "$MAIN" ] || fail "no repo line in PINS"
grep -q "^SOURCE_COMMIT = \"$MAIN" "$X/arcadedb/_build_info.py" || fail "the wheel's _build_info.py SOURCE_COMMIT is not the PINS repo commit $MAIN"
# the wheel build's jpype-stub rewrite, reproduced by wheelize.py: wheelize(main's src file at the PINS repo commit) must be the wheel's own file, for all three files
while read -r f h; do [ "$(git -C "$REPO" show "${MAIN}:src/arcadedb/$f" | python3 -I "$H/wheelize.py" | sha256sum | cut -d' ' -f1)" = "$h" ] || fail "wheelize.py does not turn main's $f at $MAIN into the wheel's copy: the overlay transform is not proven"; done <<< "$MAINFILES"
while read -r s f h; do
  case $s in nd) pr=203;; lz) pr=204;; esac
  head=$(awk -v p="ArcadeData/arcadedb-python#$pr" '$1=="pr" && $2==p{print $4}' "$H/PINS"); [ -n "$head" ] || fail "no pr line for #$pr in PINS"
  mkdir -p "$BASE/src/$s/$(dirname "$f")"; git -C "$REPO" show "${head}:src/arcadedb/$f" | python3 -I "$H/wheelize.py" > "$BASE/src/$s/$f.new" || fail "git show ${head}:src/arcadedb/$f failed in $REPO (fetch the PR branch)"
  [ "$(sha256sum "$BASE/src/$s/$f.new" | cut -d' ' -f1)" = "$h" ] || fail "overlay $s $f from head $head does not match OVERLAYS in env.sh"
  mv "$BASE/src/$s/$f.new" "$BASE/src/$s/$f"
done <<< "$OVERLAYS"
rm -rf "${X:?}"
for pair in "SHA_WHEEL_A $SHA" "SO_SHA $SO"; do set -- $pair
  cur=$(eval "echo \$$1"); if [[ $cur =~ ^[0-9a-f]{64}$ ]] && [ "$cur" != "$2" ]; then echo "pin_wheels.sh: $1 is already pinned to $cur, this wheel gives $2: refusing to re-pin"; exit 1; fi
  [ "$(grep -c "^$1=" "$H/env.sh")" = 1 ] || { echo "pin_wheels.sh: env.sh does not have exactly one $1 line"; exit 1; }
done
sed -E "s/^SHA_WHEEL_A=.*/SHA_WHEEL_A=$SHA/; s/^SO_SHA=[^ ]*/SO_SHA=$SO/" "$H/env.sh" > "$H/env.sh.new"
bash -n "$H/env.sh.new" && [ "$(grep -c -E '^(SHA_WHEEL_A|SO_SHA)=[0-9a-f]{64}( |$)' "$H/env.sh.new")" = 2 ] && chmod --reference="$H/env.sh" "$H/env.sh.new" && mv "$H/env.sh.new" "$H/env.sh" || { echo "pin_wheels.sh: env.sh.new failed its checks; env.sh unchanged"; exit 1; }
if [ -s "$H/pinned.env" ]; then TREES_ONLY=1 bash "$H/prep.sh"; else PIN=1 TREES_ONLY=1 bash "$H/prep.sh"; fi
bash "$H/pin_sums.sh"
echo "pinned: wheel $SHA, libarcadedb.so $SO. Next: record the CI run id in README.md, then the dry run."
