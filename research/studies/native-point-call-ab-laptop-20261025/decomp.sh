#!/usr/bin/env bash
# REMOVE WHEN: the native-point-call-ab-laptop study is finished. decomp.sh: the UNTIMED decomposition of the native point read (decomp_point_call.py), started through quiet_build on cores 8-15:
#   cd ~/repos/humemai/arcadedb-embedded-python/.notes/bench && NEED_GB=6 JOB_MEM_GB=8 HEAVY_CPUS=8-15 tools/quiet_build.sh repros/native-point-call-ab-laptop-20261025/decomp.sh
# Copies the native docs database of the bindings profile (1M docs, built by profile_workloads.py ingest_docs on the dev1 image) to a work directory, runs the script on the dev1 tree. Output: decomp.out.
set -u
H=$(cd "$(dirname "$0")" && pwd); TREE=${TREE:-$HOME/build-scratch/native-commitsize-ab/x/dev1}; W=${W:-$HOME/build-scratch/native-point-call-ab/decomp$([ -n "${OUTF:-}" ] && echo -after)}
SRC=${SRC:-$HOME/build-scratch/bindings-profile/full/native/docs}
rm -rf "$W"; mkdir -p "$W"; cp -r "$SRC" "$W/docs" || exit 1
env -u ARCADEDB_NATIVE_LIB -u PYTHONPATH ARCADEDB_BACKEND=native ARCADEDB_NATIVE_ISOLATE_ARGS="-Xmx4g" PYTHONPATH="$TREE" DECOMP_DB="$W/docs" NCALL="${NCALL:-100000}" \
  uv run --no-project --offline --python 3.12 --with "numpy==2.5.4" python "$H/decomp_point_call.py" > "${OUTF:-$H/decomp.out}" 2>&1
rc=$?; rm -rf "$W"; tail -3 "${OUTF:-$H/decomp.out}"; exit $rc
