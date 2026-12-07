#!/usr/bin/env bash
# fetch_published.sh (NEW 2026-11-15; REMOVE WHEN: 26.11.1.post4 is verified on PyPI, runbook step 10).
# Lists, or downloads, the published manylinux x86_64 wheel of each package for a version, and checks every download against the sha256 that PyPI lists.
# usage: fetch_published.sh --list VERSION            prints "package  filename  sha256  size  url", downloads nothing
#        fetch_published.sh VERSION DIR               downloads into DIR (created; use a disk, not /tmp), verifies sha256
# PyPI is read through its public JSON API (no login, not the GitHub quota). Needs: curl, python3, sha256sum. Run under bash.
set -euo pipefail
LIST=0
if [ "${1:-}" = "--list" ]; then LIST=1; shift; fi
V="${1:?version}"
DIR="${2:-}"
[ "$LIST" = 1 ] || [ -n "$DIR" ] || { echo "usage: fetch_published.sh --list VERSION | VERSION DIR" >&2; exit 2; }
for P in arcadedb arcadedb-jvm; do
    J=$(curl -fsS "https://pypi.org/pypi/$P/$V/json") || { echo "FAIL  PyPI has no $P $V" >&2; exit 1; }
    ROWS=$(printf '%s' "$J" | python3 -I -c '
import json, sys
d = json.load(sys.stdin)
rows = [u for u in d["urls"] if u["packagetype"] == "bdist_wheel" and "manylinux" in u["filename"] and "x86_64" in u["filename"]]
for u in rows:
    print("\t".join([sys.argv[1], u["filename"], u["digests"]["sha256"], str(u["size"]), u["url"]]))
sys.exit(0 if len(rows) == 1 else 3)
' "$P") || { echo "FAIL  $P $V: expected exactly one manylinux x86_64 wheel, got: $(printf '%s' "$ROWS" | wc -l)" >&2; exit 1; }
    if [ "$LIST" = 1 ]; then printf '%s\n' "$ROWS"; continue; fi
    mkdir -p "$DIR"
    IFS=$'\t' read -r pkg fn sha size url <<< "$ROWS"
    curl -fsS -o "$DIR/$fn" "$url"
    got=$(sha256sum "$DIR/$fn" | cut -d' ' -f1)
    if [ "$got" = "$sha" ]; then echo "PASS  $pkg $fn $size bytes sha256 $sha"; else echo "FAIL  $pkg $fn sha256 $got differs from PyPI $sha" >&2; exit 1; fi
done
