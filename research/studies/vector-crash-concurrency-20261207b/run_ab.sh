#!/usr/bin/env bash
# PRIVATE job wrapper (humemai/mmdbbench#107 smoke). The study itself is public: experiments/vector_crash/ of humemai/mmdbbench, from a checkout of
# the merged tree (VCC_CHECKOUT). A job runner starts `bash ./run_ab.sh` here with OUT=<label> in the environment (smoke). Never a result.
set -euo pipefail
CHECKOUT=${VCC_CHECKOUT:-$HOME/build-scratch/mmdb-vcc-merged}
[ -f "$CHECKOUT/experiments/vector_crash/run_ab.sh" ] || { echo "no merged tree at $CHECKOUT" >&2; exit 2; }
export JDKBASE=${JDKBASE:-$HOME/build-scratch/exact-scan-micro-20261106}
export BASE=${BASE:-$HOME/build-scratch/vector-crash-concurrency-20261207b}
export CPUS=${HUMEM_HOST_CPUS:-12-15}
cd "$CHECKOUT/experiments/vector_crash"
git -C "$CHECKOUT" rev-parse HEAD
exec bash ./run_ab.sh
