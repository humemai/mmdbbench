#!/usr/bin/env bash
# The study folder of the vector lane, small size (humemai/mmdbbench#265, rules in ../PREREG-vector-lane.md). The host's job runner starts it as
# `bash ./run_ab.sh` with OUT=<phase> in the environment, one claim per phase, in this order:
#   plan        writes schedule.json from the fixed seed (seconds, nothing timed)
#   smoke       every arm on a 10,000-vector prefix with brute-force answers (minutes, no result)
#   solo        3 solo repetitions of every cell on cpus 0-11; repetition 1 finds the operating point
#   topup1, topup2   the solo runs with no valid row yet, repeated (PREREG section 7: an invalid run is repeated at most twice), in schedule order
#   anchors     one run of every cell alone on the cpus of the first worker
#   queue       the parallel pass: one shared queue on N equal pinned workers (humemai/mmdbbench#378); needs QUEUE_WORKERS, QUEUE_BUDGET_GB,
#               QUEUE_MARGIN_MB (no defaults, set after humem-ops#771) and QUEUE_PEAKS (JSON of measured solo peaks in MiB per cell)
#   verdict     the verdict per cell and per arm, from ./run/rows.jsonl and ./run/queue.jsonl (seconds)
# Needed in the environment: MMDB_DATA (the directory of the data files; see docs/reproduce-vector.md). Optional: ARCADEDB_VERSION (default 26.12.1),
# VECLANE_WORKDIR (engine files, default ./work). Everything else is written below ./run and ./$OUT.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$HERE"
export PATH="$HOME/.local/bin:$PATH"
OUT="${OUT:?OUT names the phase}"
DATA="${MMDB_DATA:?MMDB_DATA is the directory of the data files}"
AVER="${ARCADEDB_VERSION:-26.12.1}"
WORK="${VECLANE_WORKDIR:-$HERE/work}"
export PYTHONPATH="$HERE/../.."
mkdir -p "$HERE/$OUT" "$HERE/run" "$WORK"

# numpy is imported at module top (datasets, scoring, engines), so every subcommand needs it, also plan and verdict, which read no data.
# The host has no numpy in its Python and this folder is no project. Per-arm dependencies come from cell_argv (run-plan) and the smoke loop.
vl() { uv run --no-project --with numpy python -m vector_lane "$@"; }

case "$OUT" in
  plan)
    vl plan --out "$HERE/schedule.json" ;;
  smoke)
    for arm in arcadedb_native arcadedb_jvm duckdb_vss sqlite_vec pgvector; do
      case "$arm" in
        arcadedb_native) deps=(--with numpy --with "arcadedb==$AVER") ;;
        arcadedb_jvm) deps=(--with numpy --with "arcadedb-jvm==$AVER") ;;
        duckdb_vss) deps=(--with numpy --with pyarrow --with duckdb==2.0.1) ;;
        sqlite_vec) deps=(--with numpy --with sqlite-vec) ;;
        pgvector) deps=(--with numpy --with 'psycopg[binary]' --with pgvector) ;;
      esac
      uv run --no-project "${deps[@]}" python -m vector_lane smoke --data-root "$DATA" --workdir "$WORK" \
        --out-dir "$HERE/$OUT" --arms "$arm" --heap 4g --mem-gib 6
    done ;;
  solo)
    vl run-plan --schedule "$HERE/schedule.json" --out-dir "$HERE/run" --data-root "$DATA" --workdir "$WORK" \
      --phase "$OUT" --arcadedb "$AVER" ;;
  anchors|queue)
    vl run-plan --schedule "$HERE/schedule.json" --out-dir "$HERE/run" --data-root "$DATA" --workdir "$WORK" \
      --phase "$OUT" --arcadedb "$AVER" ${QUEUE_WORKERS:+--workers "$QUEUE_WORKERS"} ${QUEUE_BUDGET_GB:+--budget-gb "$QUEUE_BUDGET_GB"} \
      ${QUEUE_MARGIN_MB:+--margin-mb "$QUEUE_MARGIN_MB"} ${QUEUE_PEAKS:+--peaks "$QUEUE_PEAKS"} ;;
  topup[12])
    vl run-plan --schedule "$HERE/schedule.json" --out-dir "$HERE/run" --data-root "$DATA" --workdir "$WORK" \
      --phase topup --arcadedb "$AVER" ;;
  verdict)
    vl verdict --out-dir "$HERE/run" | tee "$HERE/$OUT/verdict.json" ;;
  *)
    echo "unknown phase OUT=$OUT" >&2
    exit 2 ;;
esac
