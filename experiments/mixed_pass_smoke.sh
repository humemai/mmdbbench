#!/usr/bin/env bash
# Smoke of the mixed parallel pass on the REAL lane CLIs at the smallest scale (humemai/mmdbbench#648, pass of #588): the graph lane, the time series lane and
# the vector lane, in one shared queue, on stand-in data and the in-process engines (SQLite for the graph lane, SQLite and DuckDB for the time series lane, SQLite with vec1 and HumemDB for the
# vector lane). It is not a study: nothing here is a result. Each lane is set up with its own commands (smoke, plan), then `mixed_pass.py parallel` runs the one
# queue, and mixed_pass_smoke_check.py asserts scored rows, A/A copies and the pass id in every modality.
# usage: mixed_pass_smoke.sh WORKDIR     (from any folder; needs uv and a Linux host with taskset; WORKDIR is emptied first)
set -euo pipefail
W=${1:?work folder}
HERE=$(cd "$(dirname "$0")" && pwd)
rm -rf "$W" && mkdir -p "$W"
W=$(cd "$W" && pwd)
export TABLELANES_SMOKE_CAP_S=${TABLELANES_SMOKE_CAP_S:-20}
CPUS=0-1
WORKERS=0/1
GRAPH=$HERE/graph_lanes/graph_cli.py
TS=$HERE/time_series_lane/time_series_cli.py
VEC=$HERE/vector_lane/__main__.py
G_ONLY=G01,G02
T_ONLY=lastpoint,cpu-max-all-1
TABLE_COMMON=(--mem-gb 2 --cpus "$CPUS" --profile micro --solo-cpus "$CPUS" --run-name smoke --allow-foreign --gate-wait-s 1 --no-cgroup --nice 19)
G_BACKENDS=sqlite
T_BACKENDS=sqlite,duckdb
LANES=(--lane "graph=$GRAPH parallel --data-root $W/graph/data --work $W/graph/study ${TABLE_COMMON[*]} --backends $G_BACKENDS --only $G_ONLY"
       --lane "time_series=$TS parallel --data-root $W/ts/data --work $W/ts/study ${TABLE_COMMON[*]} --backends $T_BACKENDS --only $T_ONLY"
       --lane "vector=$VEC run-plan --schedule $W/vector/schedule.json --out-dir $W/vector/run --data-root $W/vector/data --workdir $W/vector/work --phase queue --run-name smoke --mem-gib 2 --heap 1g --smoke --no-cgroup")

# the union of the lanes' packages: the children of the pass run with the driver's Python (docs/reproduce-next.md)
mapfile -t DEPS < <(uv run --no-project python -I "$HERE/mixed_pass.py" deps "${LANES[@]}")
test "${#DEPS[@]}" -gt 0
X=(uv run --no-project "${DEPS[@]}" python -I)

# graph and time series: each lane's own smoke (check, prepare, load, qualify, solo on the stand-in data), then its own plan
"${X[@]}" "$GRAPH" smoke --work "$W/graph" --backends "$G_BACKENDS" --profile micro --cpus "$CPUS" --mem-gb 2 --only "$G_ONLY"
"${X[@]}" "$GRAPH" plan --data-root "$W/graph/data" --work "$W/graph/study" "${TABLE_COMMON[@]}" --backends "$G_BACKENDS" --only "$G_ONLY" --peak-fallback-gb 1 --allow-problems
"${X[@]}" "$TS" smoke --work "$W/ts" --backends "$T_BACKENDS" --profile micro --cpus "$CPUS" --mem-gb 2 --only "$T_ONLY"
"${X[@]}" "$TS" plan --data-root "$W/ts/data" --work "$W/ts/study" "${TABLE_COMMON[@]}" --backends "$T_BACKENDS" --only "$T_ONLY" --peak-fallback-gb 1 --allow-problems

# vector: stand-in files in the layout the lane's smoke reads, and a schedule of three cells whose control is on them (the registered control is on sift1m)
mkdir -p "$W/vector/data" "$W/vector/work" "$W/vector/run"
uvx_vec() { uv run --no-project --with numpy==2.5.5 --with h5py==3.16.0 python -I -c "import sys; sys.path.insert(0, sys.argv[1]); from vector_lane.__main__ import main; sys.exit(main(sys.argv[2:]))" "$HERE" "$@"; }
uvx_vec make-smoke-data --data-root "$W/vector/data" --datasets caselaw1536 sift1m
uv run --no-project --with numpy==2.5.5 python -I -c 'import json, sys; sys.path.insert(0, sys.argv[1]); from vector_lane import schedule as s; json.dump(s.build_schedule(["sqlite_vec1/sift1m", "sqlite_vec1/caselaw1536", "humemdb/caselaw1536"], control="sqlite_vec1/sift1m"), open(sys.argv[2], "w"))' "$HERE" "$W/vector/schedule.json"

# the mixed pass: plan (nothing runs), then the one queue
MX=("${X[@]}" "$HERE/mixed_pass.py")
POOL=(--work "$W/mixed" --workers "$WORKERS" --budget-gb 6 --margin-mb 256)
"${MX[@]}" plan "${POOL[@]}" "${LANES[@]}"
"${MX[@]}" parallel "${POOL[@]}" "${LANES[@]}"
"${MX[@]}" analyze "${POOL[@]}" "${LANES[@]}"
uv run --no-project python -I "$HERE/mixed_pass_smoke_check.py" "$W"
