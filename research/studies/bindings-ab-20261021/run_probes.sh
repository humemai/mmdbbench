#!/usr/bin/env bash
# REMOVE WHEN: the bindings A/B study (README.md here) is finished.
# run_probes.sh SCRIPT [args]: UNTIMED probe of this folder (q1_*, q2_*, q3_*) on cores 12,13, nice 10, small JVM, with the OV overlay (default pr390: the
# main checkout's 26.10.2 wheel plus the #390 code) as ../bindings-robust-20261021/run.sh does. Extra JVM flags: ARCADEDB_JVM_ARGS. Output: probes2-out/.
OV=${OV:-pr390}; HERE=$(cd "$(dirname "$0")" && pwd); mkdir -p "$HERE/probes2-out" "$HOME/build-scratch/bindings-robust2"
export PYTHONPATH="$HOME/build-scratch/bindings-ab-overlay/$OV:$HERE" ARCADEDB_JVM_ARGS="${ARCADEDB_JVM_ARGS:--Xmx512m}"
cd ~/repos/humemai/arcadedb-embedded-python && exec nice -n 10 taskset -c 12,13 uv run --no-sync python "$HERE/$1" "${@:2}"
