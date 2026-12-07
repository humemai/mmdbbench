#!/usr/bin/env bash
# REMOVE WHEN: the savepoint-ab study is finished. pin.sh: assemble ./pin (or $PIN_DIR) from the PR-head engine jar and an unpacked-wheel source, with PIN.txt and SHA256SUMS. Run on the laptop before mini_launch.sh.
#   JAR=~/build-scratch/jars-<sha10>/arcadedb-lib/arcadedb-engine-26.11.1-SNAPSHOT.jar PR_SHA=<sha10> ./pin.sh
# Default JAR: the 25ac27cc68 build named in the task; the PR head has since moved (fee4977660, then 359a03c729): pass the jar of the head you want and say its sha in PR_SHA.
set -eu; H=$(cd "$(dirname "$0")" && pwd); P=${PIN_DIR:-$HOME/build-scratch/savepoint-ab-laptop-20261023/pin}
JAR=${JAR:-$HOME/build-scratch/jars-93a5781ed5/arcadedb-lib/arcadedb-engine-26.11.1-SNAPSHOT.jar}; PR_SHA=${PR_SHA:-93a5781ed5}
WHEEL=${WHEEL:-$HOME/build-scratch/sync-7f65a6e642/arcadedb_embedded-26.11.1.dev0-cp312-cp312-manylinux_2_34_x86_64.whl}   # the wheel bisect.sh of gav-restore-7f65a6e642 unpacks
[ -f "$JAR" ] || { echo "engine jar not found: $JAR (not built yet? pass JAR=...)"; exit 1; }; [ -f "$WHEEL" ] || { echo "wheel not found: $WHEEL"; exit 1; }
rm -rf "$P"; mkdir -p "$P/wheel" "$P/engine"; cp "$WHEEL" "$P/wheel/"; cp "$JAR" "$P/engine/$(basename "$JAR")"
has=$(python3 -I -c 'import sys,zipfile; print("com/arcadedb/database/StatementSavepoint.class" in zipfile.ZipFile(sys.argv[1]).namelist())' "$JAR")
{ echo "PR ArcadeData/arcadedb#10572 merge commit $PR_SHA (engine jar below; both arms run this one file)"; echo "engine jar: $JAR"; echo "engine sha256: $(sha256sum "$JAR" | cut -d' ' -f1)  bytes $(stat -c %s "$JAR")"
  echo "contains StatementSavepoint.class: $has"; echo "wheel: $WHEEL"; echo "wheel sha256: $(sha256sum "$WHEEL" | cut -d' ' -f1)"; echo "pinned $(date -Is)"; } > "$P/PIN.txt"
( cd "$P" && find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS ); cat "$P/PIN.txt"
[ "$has" = True ] || echo "WARNING: this jar has no StatementSavepoint class: it is not a PR-head build (fine for the laptop smoke only)"
