#!/usr/bin/env bash
# Download the published OpenAlex works (Hugging Face dataset humemai/mmdbbench-openalex) into DIR with 8 parallel connections, files named in SHA256SUMS.
# Usage: fetch_openalex_published.sh DIR all|small|large   (small: small/, ids/ and the first 40 files of large/; large: large/ and ids/)
# Nothing is checked here: check_openalex_published.py compares every file with SHA256SUMS and the pin.
set -euo pipefail
dir="$1"; what="$2"
base="https://huggingface.co/datasets/humemai/mmdbbench-openalex/resolve/main"
mkdir -p "$dir"
curl -sSfL --retry 5 --retry-all-errors -o "$dir/SHA256SUMS" "$base/SHA256SUMS"
awk '{print $2}' "$dir/SHA256SUMS" | grep -v '^SHA256SUMS$' | LC_ALL=C sort > "$dir/.all"
case "$what" in
  all) cp "$dir/.all" "$dir/.want" ;;
  small) { grep -E '^(small|ids)/' "$dir/.all"; grep '^large/' "$dir/.all" | sed -n '1,40p'; } > "$dir/.want" ;;
  large) { grep -E '^(large|ids)/' "$dir/.all"; } > "$dir/.want" ;;
  *) echo "unknown: $what" >&2; exit 2 ;;
esac
export base dir
fetch() { f="$1"; mkdir -p "$dir/$(dirname "$f")"; curl -sSfL --retry 8 --retry-all-errors --retry-delay 5 -o "$dir/$f.part" "$base/$f" && mv "$dir/$f.part" "$dir/$f"; }
export -f fetch
xargs -P 8 -n 1 bash -c 'fetch "$0"' < "$dir/.want"
echo "fetched $(wc -l < "$dir/.want") files"
