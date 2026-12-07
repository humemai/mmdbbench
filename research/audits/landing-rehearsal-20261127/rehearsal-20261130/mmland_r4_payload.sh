#!/usr/bin/env bash
# mmland_r4_payload.sh TREE L: after the landing merge, export the payload into the scratch tree and the scratch site (no build).
set -euo pipefail
TREE=$1 L=$2
cd "$TREE"
export PYTHONDONTWRITEBYTECODE=1
BENCH_ENGINE_COMMIT=c0ffee261 BENCH_LARGE_ENGINE_COMMIT=a3a5d1245 BENCH_COMPARATOR_PIN=e85469273,a3a5d1245 \
BENCH_MP_ARMS=fp32,arcsrv,arango,duckvss,ladybug,mongo,pgvector,qdrant,redis,sqlitevec \
nice -n 19 .venv/bin/python experiments/refresh_web_page.py --no-build --site "$L/site"
