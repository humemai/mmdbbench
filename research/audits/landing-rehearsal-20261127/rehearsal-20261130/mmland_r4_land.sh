#!/usr/bin/env bash
# mmland_r4_land.sh TREE L [land_stage args]: the checklist's step 7 against a scratch tree, a scratch site and an unresolvable bench host.
set -euo pipefail
TREE=$1 L=$2; shift 2
cd "$TREE"
export PYTHONDONTWRITEBYTECODE=1 BENCH_LAND_HOST=nohost.invalid BENCH_LAND_SITE=$L/site BENCH_LAND_SCRATCH=$L/scratch
P=c0ffee261
ex=(); for a in fp32 arcsrv arango duckvss ladybug mongo pgvector qdrant redis; do ex+=(--overlay-exclude "$a@old"); done
BENCH_LAND_PULLED_FILE=$L/arc_rows.jsonl BENCH_COMPARATOR_PIN=e85469273,a3a5d1245 \
BENCH_MP_ARMS=fp32,arcsrv,arango,duckvss,ladybug,mongo,pgvector,qdrant,redis,sqlitevec \
nice -n 19 .venv/bin/python experiments/land_stage.py --pin $P --large-pin a3a5d1245 \
  --overlay-merge "old:a3a5d1245:$L/old" --overlay-merge "cmp:a3a5d1245:$L/cmp" \
  --overlay-merge "jvm:$P:$L/jvm" --overlay-merge "native:$P:$L/native" "${ex[@]}" \
  --message "Land the 26.12.1 small rows" "$@"
