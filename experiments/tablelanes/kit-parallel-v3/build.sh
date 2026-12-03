#!/usr/bin/env bash
# Builds the study folder (the "kit") of the third parallel pass of the table lanes: humemai/mmdbbench#302 and #118, registration PREREG-parallel-v3.md.
# usage: build.sh COMMIT OUT_DIR SOLO_SHA256   (run inside a clone of humemai/mmdbbench; OUT_DIR must not exist)
#   COMMIT       the harness commit the kit runs (its experiments/ and docs/reproduce.md go into OUT_DIR/repo, byte for byte)
#   SOLO_SHA256  SHA-256 of the first pass's rows.jsonl on the host (the solo rows it reuses); the claim `reuse` refuses any other file
# The kit holds no data and no kit zip: the SF1 data of the first pass stays where it is (config.env TL_DATA) and `check` verifies it against
# repo/experiments/tablelanes/inputs_sf1.json. Never edit a built kit: SHA256SUMS is checked at the start of every claim; build a new one.
set -euo pipefail
COMMIT=${1:?COMMIT}; OUT=${2:?OUT_DIR}; SOLO=${3:?SOLO_SHA256}
[[ "$SOLO" =~ ^[0-9a-f]{64}$ ]] || { echo "SOLO_SHA256 is not a SHA-256" >&2; exit 2; }
[ ! -e "$OUT" ] || { echo "$OUT exists; build into a new folder" >&2; exit 2; }
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
REPO=$(git -C "$HERE" rev-parse --show-toplevel)
FULL=$(git -C "$REPO" rev-parse "$COMMIT^{commit}")
mkdir -p "$OUT/repo"
git -C "$REPO" archive "$FULL" experiments docs/reproduce.md | tar -x -C "$OUT/repo"
cp "$HERE/run_ab.sh" "$OUT/run_ab.sh"
chmod +x "$OUT/run_ab.sh"
sed "s/@SOLO_SHA256@/$SOLO/" "$HERE/config.env" > "$OUT/config.env"
sed "s/@COMMIT@/$FULL/" "$HERE/README.txt" > "$OUT/README.txt"
bash -n "$OUT/run_ab.sh" && bash -n "$OUT/repo/experiments/tablelanes/run_ab.sh"
(cd "$OUT" && find . -type f ! -name SHA256SUMS -print0 | LC_ALL=C sort -z | xargs -0 sha256sum > SHA256SUMS)
echo "kit $OUT at $FULL: $(wc -l < "$OUT/SHA256SUMS") files"
