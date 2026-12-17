#!/usr/bin/env bash
# sums.sh: write SHA256SUMS of this kit (every file but results/ and SHA256SUMS itself). Run it once in the copy of the kit that goes to a study root, after the last edit: run_ab.sh refuses a kit that differs from it. The repo does not carry the file (it would go stale with every edit).
set -eu
cd "$(dirname "$0")"
find . -type f ! -path './results/*' ! -name SHA256SUMS ! -name '*.class' | LC_ALL=C sort | xargs sha256sum > SHA256SUMS
echo "sums.sh: $(wc -l < SHA256SUMS) files in $PWD/SHA256SUMS"
