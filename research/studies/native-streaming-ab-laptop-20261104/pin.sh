#!/usr/bin/env bash
# REMOVE WHEN: the native-streaming-ab-laptop-20261104 study is finished. pin.sh WHEEL WHEEL_COMMIT CI_RUN: the one step that stands between this folder and its release. WHEEL = the main CI native wheel (~/build-scratch/native-gb-binary-vectors-ab-20261104/dl-7e64c5e/), WHEEL_COMMIT = the commit that run built (40 characters), CI_RUN = its run id.
# It (1) checks that every arcadedb/_native/*.py of the wheel except __init__.py is byte-identical to origin/main (the base of PR 242, REPO=~/build-scratch/wt-stream) AND to WHEEL_COMMIT, and that the wheel's _build_info.py names WHEEL_COMMIT, so the wheel IS main for the native Python files,
# (2) writes wheel.env ONCE (refuses to overwrite), (3) appends the wheel to SHA256SUMS and a `path` line to PINS, (4) builds the two trees and pins their hashes (PIN=1 TREES_ONLY=1 prep.sh -> pinned.env). Untimed, a few seconds; no engine, no workload.
set -eu
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"
W=${1:?wheel path}; M=${2:?wheel commit (40 chars)}; R=${3:?CI run id}; REPO=${REPO:-$HOME/build-scratch/wt-stream}; BASE_REF=${BASE_REF:-1b315c1318157a321f1f17a2c9c9475657e8418e}
[ -s "$H/wheel.env" ] && { echo "wheel.env exists: refusing to pin again (delete it on purpose to re-pin)"; exit 1; }
[ ${#M} = 40 ] || { echo "WHEEL_COMMIT must be the full 40-character sha"; exit 1; }
mkdir -p "$BASE"; T=$(mktemp -d "$BASE/pin.XXXXXX") && trap 'rm -rf "$T"' EXIT
unzip -q "$W" -d "$T"
grep -qx "SOURCE_COMMIT = \"$M\"  # .*" "$T/arcadedb/_build_info.py" || { echo "wheel _build_info.py SOURCE_COMMIT is not $M: stop (not the wheel of that commit)"; exit 1; }
n=0
for f in $(git -C "$REPO" ls-tree -r --name-only "$BASE_REF" src/arcadedb/_native | grep '\.py$' | grep -v '/__init__\.py$'); do
  rel=${f#src/}
  w=$(sha256sum "$T/$rel" 2> /dev/null | cut -d' ' -f1)
  [ "$(git -C "$REPO" show "$BASE_REF:$f" | sha256sum | cut -d' ' -f1)" = "$w" ] || { echo "wheel file $rel differs from main $BASE_REF: stop (not main's native Python)"; exit 1; }
  [ "$(git -C "$REPO" show "$M:$f" | sha256sum | cut -d' ' -f1)" = "$w" ] || { echo "wheel file $rel differs from $M: stop"; exit 1; }
  n=$((n + 1))
done
echo "wheel built from $M (_build_info); $n _native python files byte-identical to main $BASE_REF and to $M"
SO=$(sha256sum "$T/arcadedb/_native/libarcadedb.so" | cut -d' ' -f1); DA=$(sha256sum "$T/arcadedb/_native/database.py" | cut -d' ' -f1); SW=$(sha256sum "$W" | cut -d' ' -f1)
[ "$DA" != "$DATABASE_B" ] || { echo "main's database.py equals PR 242's: nothing to compare"; exit 1; }
printf 'MAIN_SHA=%s\nCI_RUN=%s\nWHEEL_A=%s\nSHA_WHEEL_A=%s\nDATABASE_A=%s   # sha256 of src/arcadedb/_native/database.py in the wheel = main\nSO_SHA=%s   # libarcadedb.so, the same file in A and B\n' "$M" "$R" "$(readlink -f "$W")" "$SW" "$DA" "$SO" > "$H/wheel.env.new"
mv -n "$H/wheel.env.new" "$H/wheel.env"; . "$H/wheel.env"
printf '%s  %s\n' "$SW" "$WHEEL_A" >> "$H/SHA256SUMS"
printf 'path %s\n' "$WHEEL_A" >> "$H/PINS"
PIN=1 TREES_ONLY=1 bash "$H/prep.sh"
echo "pinned: $(tr '\n' ' ' < "$H/wheel.env") $(tr '\n' ' ' < "$H/pinned.env")"
