#!/usr/bin/env bash
# REMOVE WHEN: the native-update-bisect study (README.md here) is finished.
# fetch.sh: download the four native x86_64 wheels of the study, each into its OWN new directory under $BASE/src, and check each sha256 against the pin of env.sh (PyPI metadata for the three published wheels; the CI artifact for the post1 stand-in).
# Network only: it starts no benchmark, no pinned process and no container. Idempotent: a directory that already holds the file with the right sha256 is left alone; a file with another sha256 stops the script (exit 1).
set -euo pipefail
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"
fetch_pypi() { # DIR FILE URL SHA256
  local d=$1 f=$2 url=$3 sha=$4
  mkdir -p "$d"
  if [ ! -s "$d/$f" ]; then curl -fsS --retry 3 -o "$d/$f.part" "$url" && mv "$d/$f.part" "$d/$f"; fi
  [ "$(sha256sum "$d/$f" | cut -d' ' -f1)" = "$sha" ] || { echo "fetch.sh: $d/$f has another sha256 than the pin $sha" >&2; exit 1; }
  echo "fetch.sh: $d/$f ok $sha"
}
fetch_pypi "$SRC_DIR_A"  "$FILE_A"  "$URL_A"  "$SHA_A"
fetch_pypi "$SRC_DIR_P2" "$FILE_P2" "$URL_P2" "$SHA_P2"
fetch_pypi "$SRC_DIR_P3" "$FILE_P3" "$URL_P3" "$SHA_P3"
# post1 stand-in: the wheel of the CI run that built the tag 26.11.1.post1 (commit dbe1670, Release native run 42744219731, artifact native-wheel-linux-x86_64 id 13731027735). The run failed only in two Windows parity legs; its linux-x86_64 image and wheel job succeeded. PyPI has no native post1.
if [ ! -s "$SRC_DIR_P1/$FILE_P1" ]; then
  mkdir -p "$SRC_DIR_P1/dl"
  gh run download "$CI_RUN_P1" -R ArcadeData/arcadedb-python -n native-wheel-linux-x86_64 -D "$SRC_DIR_P1/dl"
  mv "$SRC_DIR_P1/dl/$FILE_P1" "$SRC_DIR_P1/$FILE_P1" && rmdir "$SRC_DIR_P1/dl"
fi
[ "$(sha256sum "$SRC_DIR_P1/$FILE_P1" | cut -d' ' -f1)" = "$SHA_P1" ] || { echo "fetch.sh: $SRC_DIR_P1/$FILE_P1 has another sha256 than the pin $SHA_P1" >&2; exit 1; }
echo "fetch.sh: $SRC_DIR_P1/$FILE_P1 ok $SHA_P1"
