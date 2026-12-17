#!/usr/bin/env bash
# sums.sh: write SHA256SUMS of this kit (every file but results/ and SHA256SUMS itself). Run it once in the copy of the kit that goes to a study root, after the last edit: run_ab.sh refuses a kit that differs from it. The repo does not carry the file (it would go stale with every edit).
set -euo pipefail
cd "$(dirname "$0")"
tmp=$(mktemp SHA256SUMS.XXXXXX)   # a failing stage of the pipeline must not leave a partial manifest, nor truncate the previous one: publish only by rename
trap 'rm -f "$tmp"' EXIT
find . -type f ! -path './results/*' ! -name SHA256SUMS ! -name 'SHA256SUMS.*' ! -name '*.class' | LC_ALL=C sort | xargs sha256sum > "$tmp"
chmod 644 "$tmp"
mv "$tmp" SHA256SUMS
trap - EXIT
echo "sums.sh: $(wc -l < SHA256SUMS) files in $PWD/SHA256SUMS"
