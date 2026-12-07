#!/usr/bin/env bash
# scratch rehearsal only: no --apply, the bench host name is unresolvable, the site is a scratch folder
set -u
S=$HOME/build-scratch/land-dress-2611; D=$HOME/build-scratch/land-rehearse-five
cd "$D" || exit 2
export BENCH_LAND_HOST=rehearsal.invalid BENCH_LAND_SITE=$S/site BENCH_LAND_SCRATCH=$S/land_scratch
export BENCH_LAND_PULLED_FILE=${ROWS:-$S/five_rows.jsonl} BENCH_COMPARATOR_PIN=e85469273
export BENCH_MP_ARMS=fp32,arcsrv,arango,duckvss,ladybug,mongo,pgvector,qdrant,redis,sqlitevec
nice .venv/bin/python experiments/land_stage.py --pin "${PIN:-a3a5d1245}" --large-pin a3a5d1245 --message "scratch rehearsal" "$@"
