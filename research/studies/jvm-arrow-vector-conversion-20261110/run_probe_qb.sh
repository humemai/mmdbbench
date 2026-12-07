#!/usr/bin/env bash
# run_probe_qb.sh LABEL [TREE]: probe_vec.py on one tree through quiet_build (cores 14-15). REMOVE WHEN: the fix is merged.
set -u
H=$(cd "$(dirname "$0")" && pwd); LABEL=${1:?label}; TREE=${2:-$HOME/build-scratch/wt-vecconv-tree}
mkdir -p "$HOME/build-scratch/wt-vecconv-work"
HEAVY_CPUS=${HEAVY_CPUS:-14-15} NEED_GB=4 JOB_MEM_GB=4 QB_JOB=vecconv-probe-$LABEL \
  bash "$HOME/repos/humemai/arcadedb-embedded-python/.notes/bench/tools/quiet_build.sh" \
  env -u ARCADEDB_NATIVE_LIB -u ARCADEDB_BACKEND -u PYTHONPATH PYTHONDONTWRITEBYTECODE=1 \
  uv run --no-project --offline --python 3.12 --with numpy==2.5.4 --with pyarrow==26.0.0 --with JPype1==1.7.1 \
  python -I "$H/probe_vec.py" "$TREE" > "$H/out/probe.$LABEL.json" 2> "$H/out/probe.$LABEL.err" < /dev/null
echo "probe $LABEL rc=$?"; tail -3 "$H/out/probe.$LABEL.err"
