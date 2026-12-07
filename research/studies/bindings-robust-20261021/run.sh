#!/usr/bin/env bash
# REMOVE WHEN: the bindings robustness study (FINDINGS.md here) is read and #390/#391 are merged or dropped.
# run.sh SCRIPT [args]: runs a probe on cores 4,5,8,9,12,13, nice 10, JVM heap 1g, with the OV overlay (default pr390; pr391 for p3/p4/p5)
# on top of the main checkout's built wheel. polars comes from `uv run --with` (not in the main venv). Scratch data: ~/build-scratch/bindings-robust.
OV=${OV:-pr390}; HERE=$(cd "$(dirname "$0")" && pwd)
export PYTHONPATH="$HOME/build-scratch/bindings-ab-overlay/$OV:$HERE" ARCADEDB_JVM_ARGS="${ARCADEDB_JVM_ARGS:--Xmx1g}" OV
mkdir -p "$HOME/build-scratch/bindings-robust"
cd ~/repos/humemai/arcadedb-embedded-python && exec nice -n 10 taskset -c 4,5,8,9,12,13 uv run --no-sync --with polars python "$HERE/$1" "${@:2}"
