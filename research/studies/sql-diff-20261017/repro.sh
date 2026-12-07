#!/usr/bin/env bash
# repro.sh repro/<file>.json [REPS]   (ArcadeDB in docker on cores 12-15, oracles in-process)
F=$(cd "$(dirname "$0")" && pwd)
exec taskset -c ${ARC_CPUS:-12-15} nice -n 10 uv run --no-project --with duckdb python -I "$F/repro.py" "$@"
