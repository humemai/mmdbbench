#!/usr/bin/env bash
# REMOVE WHEN: the native-gc-ingest-ab-laptop-20261104 study is finished. pin.sh WHEEL MAIN_SHA CI_RUN: the one step that stands between this folder and its dry run. WHEEL = the main CI native wheel (copy in $BASE/dl-<sha7>/, from CI run CI_RUN of ArcadeData/arcadedb-python, artifact native-wheel-linux-x86_64),
# MAIN_SHA = the commit that run built (40 characters), CI_RUN = its run id. It (1) checks that MAIN_SHA is the sha on the `repo` line of PINS and that the wheel's arcadedb/_native/*.py files are byte-identical to main's src/arcadedb at MAIN_SHA (git objects of REPO, default ~/build-scratch/wt-gc-native), so the wheel IS main,
# (2) checks that PR 240's database.py is that main file plus added lines only (no line removed), (3) writes wheel.env ONCE (refuses to overwrite), (4) appends the wheel to SHA256SUMS and a `path` line to PINS, (5) builds the two trees and pins their hashes (PIN=1 TREES_ONLY=1 prep.sh -> pinned.env). Untimed, a few seconds; no workload, no engine.
set -eu
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"
W=${1:?wheel path}; M=${2:?main sha (40 chars)}; R=${3:?CI run id}; REPO=${REPO:-$HOME/build-scratch/wt-gc-native}
[ -s "$H/wheel.env" ] && { echo "wheel.env exists: refusing to pin again (delete it on purpose to re-pin)"; exit 1; }
[ ${#M} = 40 ] || { echo "MAIN_SHA must be the full 40-character sha"; exit 1; }
grep -q "^repo ArcadeData/arcadedb-python $M native src/arcadedb/_native\$" "$H/PINS" || { echo "PINS has no 'repo ArcadeData/arcadedb-python $M native src/arcadedb/_native' line: re-pin PINS (and check that PR 240 still applies on that main) first"; exit 1; }
T=$(mktemp -d "$BASE/pin.XXXXXX") && trap 'rm -rf "$T"' EXIT
unzip -q "$W" -d "$T"
n=0
grep -qx "SOURCE_COMMIT = \"$M\"  # .*" "$T/arcadedb/_build_info.py" || { echo "wheel _build_info.py SOURCE_COMMIT is not $M: stop (not the wheel of that commit)"; exit 1; }
# the native wheel build rewrites `import jpype` lines and the default backend in the other modules, so byte equality is checked on
# src/arcadedb/_native/*.py except __init__.py (the backend line): those are the files this study's arms run
for f in $(git -C "$REPO" ls-tree -r --name-only "$M" src/arcadedb/_native | grep '\.py$' | grep -v '/__init__\.py$'); do
  rel=${f#src/}
  [ "$(git -C "$REPO" show "$M:$f" | sha256sum | cut -d' ' -f1)" = "$(sha256sum "$T/$rel" 2> /dev/null | cut -d' ' -f1)" ] || { echo "wheel file $rel differs from main $M: stop (not the wheel of that commit)"; exit 1; }
  n=$((n + 1))
done
echo "wheel built from main $M (_build_info), $n _native python files byte-identical"
SO=$(sha256sum "$T/arcadedb/_native/libarcadedb.so" | cut -d' ' -f1); DA=$(sha256sum "$T/arcadedb/_native/database.py" | cut -d' ' -f1); SW=$(sha256sum "$W" | cut -d' ' -f1)
[ "$DA" != "$DATABASE_B" ] || { echo "main's database.py equals PR 240's: nothing to compare"; exit 1; }
# PR 240's file = main's file plus added lines: diff reports no removed or changed line ('<' lines); `diff` exits 1 when the files differ, so its status is not read
[ -z "$(diff "$T/arcadedb/_native/database.py" "$DATABASE_B_FILE" | grep -c '^<' | grep -v '^0$')" ] || { echo "PR 240's database.py removes or changes a line of main's: stop (the arm is not 'A plus the pause')"; exit 1; }
printf 'MAIN_SHA=%s\nCI_RUN=%s\nWHEEL_A=%s\nSHA_WHEEL_A=%s\nDATABASE_A=%s   # sha256 of src/arcadedb/_native/database.py in the wheel = main\nSO_SHA=%s   # libarcadedb.so, the same file in A and B\n' "$M" "$R" "$(readlink -f "$W")" "$SW" "$DA" "$SO" > "$H/wheel.env.new"
mv -n "$H/wheel.env.new" "$H/wheel.env"; . "$H/wheel.env"
printf '%s  %s\n' "$SW" "$WHEEL_A" >> "$H/SHA256SUMS"
printf 'path %s\n' "$WHEEL_A" >> "$H/PINS"
PIN=1 TREES_ONLY=1 bash "$H/prep.sh"
echo "pinned: $(tr '\n' ' ' < "$H/wheel.env") $(tr '\n' ' ' < "$H/pinned.env")"
