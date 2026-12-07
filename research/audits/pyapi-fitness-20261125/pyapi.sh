#!/usr/bin/env bash
# Steps of the Python API fitness study. Nothing here calls a model except `submit`, `wait`, `chain` and `canary` (through pyapi_run.py), which need the key in
# ANTHROPIC_API_KEY of that one command (never printed, never written). Laptop work: cores 12-15 (os.sched_setaffinity in the Python process) at nice 19.
#   pyapi.sh prepare wheels|envs|templates ...     pyapi.sh docs fetch|build|arcadedb ...     pyapi.sh gold [--cells ..] [--tasks ..]
#   pyapi.sh run STEP [args]     STEP: init plan submit wait score chain canary estimate opus-check table
#   pyapi.sh dry [--samples N]   the whole harness against a stub model over a mock transport (the after cells run on the before wheels)
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$HERE"
export PYTHONDONTWRITEBYTECODE=1
step=$1; shift || true
case "$step" in
  prepare) nice -n 19 uv run --no-project --python 3.12 python pyapi_prepare.py "$@" ;;
  docs)    uv run --no-project --python 3.12 python pyapi_docs.py "$@" ;;
  gold)    nice -n 19 uv run --no-project --python 3.12 python pyapi_gold.py "$@" ;;
  run)     nice -n 19 uv run --no-project --python 3.12 --with anthropic==2.13.0 python pyapi_run.py "$@" ;;
  dry)     PYAPI_AFTER_STAND_IN=1 PYAPI_RUN_TIMEOUT=30 nice -n 19 uv run --no-project --python 3.12 --with anthropic==2.13.0 python pyapi_run.py dry "$@" ;;
  prereg)  uv run --no-project --python 3.12 --with anthropic==2.13.0 python pyapi_make_prereg.py ;;
  *) echo "unknown step $step" >&2; exit 2 ;;
esac
