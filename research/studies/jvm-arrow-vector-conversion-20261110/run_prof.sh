#!/usr/bin/env bash
# run_prof.sh LABEL TREE: the UNTIMED profile of prof_vec.py on one wheel tree, fresh process per run, on the cores quiet_build gives it (HEAVY_CPUS=14-15).
# Writes out/LABEL.<shape>.<mode>.<rep>.json. Start it ONLY through tools/quiet_build.sh (see run_prof_qb.sh). REMOVE WHEN: the fix is merged.
set -u
H=$(cd "$(dirname "$0")" && pwd)
LABEL=${1:?label}; TREE=${2:?tree}
PYV=3.12; NP=2.5.4; PA=26.0.0; JP=1.7.1
mkdir -p "$H/out" "$HOME/build-scratch/wt-vecconv-work"
run() { # SHAPE MODE REP
  local W=$HOME/build-scratch/wt-vecconv-work/$LABEL.$1.$2.$3
  rm -rf "$W" && mkdir -p "$W" || return 1
  env -u ARCADEDB_NATIVE_LIB -u ARCADEDB_BACKEND -u PYTHONPATH PYTHONDONTWRITEBYTECODE=1 GLUE_DB="$W/db" \
    uv run --no-project --offline --python "$PYV" --with "numpy==$NP" --with "pyarrow==$PA" --with "JPype1==$JP" \
    python -I "$H/prof_vec.py" "$TREE" "$H/out/$LABEL.$1.$2.$3.json" "$1" "$2" < /dev/null
  local rc=$?
  rm -rf "$W"
  return $rc
}
for rep in 1 2 3; do run l3d wall $rep || echo "run_prof.sh: l3d wall $rep FAILED rc=$?"; done
run e2 wall 1 || echo "run_prof.sh: e2 wall FAILED"
run sc wall 1 || echo "run_prof.sh: sc wall FAILED"
run l3d cprofile 1 || echo "run_prof.sh: cprofile FAILED"
run l3d tracemalloc 1 || echo "run_prof.sh: tracemalloc FAILED"
echo "run_prof.sh: $LABEL done"
