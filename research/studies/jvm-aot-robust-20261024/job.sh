#!/usr/bin/env bash
# REMOVE WHEN: the jvm-aot-cache PR is merged and its matrix is in the PR body. job.sh: run every child with `uv run --offline --with JPype1==1.7.1`, overlay the branch's aot.py+jvm.py on the merged-main wheel, run driver.py on cores 0-5 (never 6,7). Usage: via quiet_build.sh, OUT=<dir> env.
set -u; H=$(cd "$(dirname "$0")" && pwd); B=${B:-$HOME/build-scratch/aot-pr-probe}; OUT=${OUT:-$B/out}; mkdir -p "$OUT"
WHEEL=$(ls $HOME/build-scratch/wheel-main-2817fd1c3f/*.whl); INST=$B/inst
if [ ! -d "$INST/arcadedb_embedded" ]; then unzip -q "$WHEEL" -d "$INST"; fi
cp "${SRC:-$HOME/build-scratch/aot-pr/bindings/python/src/arcadedb_embedded}"/aot.py "${SRC:-$HOME/build-scratch/aot-pr/bindings/python/src/arcadedb_embedded}"/jvm.py "$INST/arcadedb_embedded/"
export UV_CACHE_DIR=$HOME/.cache/uv
PY="uv run --no-project --offline --python 3.14 --with JPype1==1.7.1 python"
export OUT INST PY; echo "job start $(date -Is) PY=$PY" > "$OUT/job.log"
exec taskset -c 0-5 python3 "$H/driver.py" >> "$OUT/job.log" 2>&1
