#!/usr/bin/env bash
# k28-sums.sh KITDIR: write SHA256SUMS over every file of the kit but SHA256SUMS itself and PREREG-comment*.md copies, then verify it.
set -euo pipefail
cd "$1"
find . -type f ! -name SHA256SUMS ! -name 'PREREG-comment*' ! -path '*/__pycache__/*' | sed 's|^\./||' | LC_ALL=C sort >.files.tmp
grep -v '^\.files\.tmp$' .files.tmp | xargs -d '\n' sha256sum >SHA256SUMS.new
rm .files.tmp
mv SHA256SUMS.new SHA256SUMS
sha256sum --quiet -c SHA256SUMS
echo "files $(wc -l <SHA256SUMS)  sha256(SHA256SUMS) $(sha256sum SHA256SUMS | cut -d' ' -f1)"
