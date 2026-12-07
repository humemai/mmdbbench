#!/usr/bin/env bash
# probe.sh [A|B]: the UNTIMED probe (probe_temporal.py) on both wheels (tree A = as shipped; B = prototype once prep.sh built it). Start it through quiet_build:  NEED_GB=3 JOB_MEM_GB=5 HEAVY_CPUS=14,15 tools/quiet_build.sh ./repros/<folder>/probe.sh
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"; ARM=${1:-A}; mkdir -p "$WORK"
for KIND in jvm native; do
  T=$(tree_of $KIND $ARM); [ -d "$T" ] || { echo "no tree $T"; continue; }
  if [ $KIND = jvm ]; then W="--with jpype1==$JPYPE"; E="ARCADEDB_JVM_ARGS=$JVM_ARGS"; else W=""; E="ARCADEDB_BACKEND=native ARCADEDB_NATIVE_ISOLATE_ARGS=$ISOLATE_ARGS"; fi
  echo "== $KIND arm $ARM ($T)"
  env -u PYTHONPATH $E PYTHONPATH="$T" taskset -c 14,15 uv run --no-project --offline --python "$PYV" --with "numpy==$NP" $W python "$H/probe_temporal.py" $KIND 2>&1 | tail -n 30
done
