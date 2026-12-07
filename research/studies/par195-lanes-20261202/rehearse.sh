#!/usr/bin/env bash
# rehearse.sh [BUILD]: the whole pass on the laptop with made-up rows: the smoke claim, every scheduled claim, a top-up of one injected failure, the
# analysis, and a check that the planted shifts are found. No docker, no host. Never a result. Run it under the heavy-work locks, pinned to cores 12-15.
set -euo pipefail
NOTES="$(cd "$(dirname "$0")" && pwd)"
BUILD="${1:-$HOME/build-scratch/par195/build/cmp-par195-2612-s-20261202}"
W="$HOME/build-scratch/par195/rehearsal-$(date +%Y%m%d-%H%M%S)"
test ! -e "$W"
mkdir -p "$W"
cp -a "$BUILD" "$W/study"
S="$W/study"
export PYTHONDONTWRITEBYTECODE=1 CMP_LOCAL=1 CMP_LOCAL_CPUS=0-11 PAR_FAKE_RUNNER="$NOTES/fake_runner.py" PAR_FAKE_TRUTH="$W/truth.json"
export BENCH_CPU_DMA_LATENCY_US=10 CMP_LANE_MEM_GB=48
PY=(uv run --no-project python)
"${PY[@]}" -I "$NOTES/rehearse_check.py" setup "$W" "$S"
claims="$("${PY[@]}" -I -c 'import json,sys; print(" ".join(sorted(json.load(open(sys.argv[1]))["claims"])))' "$S/schedule.json")"
for c in $claims t1; do
    rc=0
    OUT="$c" "${PY[@]}" "$S/pair_driver.py" >"$W/$c.stdout" 2>&1 || rc=$?
    echo "$c rc=$rc $(grep '^RESULT' "$S/$c/SUMMARY.txt" || tail -n 3 "$W/$c.stdout")"
    if [ "$rc" != 0 ] && [ "$rc" != 6 ]; then exit "$rc"; fi
done
mkdir -p "$W/runs" "$W/smoke"
cp -a "$S/m1" "$W/smoke/m1"
"${PY[@]}" -I "$S/smoke_judge.py" "$S" "$W/smoke" | tail -n 4
for c in $claims t1; do cp -a "$S/$c" "$W/runs/$c"; done
uv run --no-project --with numpy --with scipy python -I "$S/analyze.py" "$S" "$W/runs" "$W/analysis"
"${PY[@]}" -I "$NOTES/rehearse_check.py" judge "$W" "$W/analysis"
