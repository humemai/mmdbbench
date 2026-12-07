#!/usr/bin/env bash
# REMOVE WHEN: the native-update-bisect study (README.md here) is finished.
# fetch-rebuild.sh: download the CI-BUILT native wheel of the post3 commit (README amendment 5, arm B of the variant "rebuild") into its own new directory under $SRC and check its sha256 against the pin of env.sh.
# Source: GitHub run 43520464492 of ArcadeData/arcadedb-python (workflow 'Test native (arcadedb)', workflow_dispatch on release/26.11.1.post3, commit 55b427a51d2e0b7a6c8c4a95c97c06ded38fb10d), artifact native-wheel-linux-x86_64 (about 62 MB, our own CI artifact).
# Network only: it starts no benchmark. Idempotent: a directory that already holds the file with the right sha256 is left alone; another sha256 stops the script (exit 1).
set -euo pipefail
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"
d=$SRC_DIR_P3CI; f=$FILE_P3CI
mkdir -p "$d"
if [ ! -s "$d/$f" ]; then
  mkdir -p "$d/dl"
  [ -s "$d/dl/$f" ] || gh run download "$CI_RUN_P3CI" -R ArcadeData/arcadedb-python -n native-wheel-linux-x86_64 -D "$d/dl"
  mv "$d/dl/$f" "$d/$f" && rmdir "$d/dl"
fi
[ "$(sha256sum "$d/$f" | cut -d' ' -f1)" = "$SHA_P3CI" ] || { echo "fetch-rebuild.sh: $d/$f has another sha256 than the pin $SHA_P3CI" >&2; exit 1; }
echo "fetch-rebuild.sh: $d/$f ok $SHA_P3CI"
