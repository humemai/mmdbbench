#!/usr/bin/env bash
# Plan A, the page arms of the fitness study. Only `chain` calls a model and needs ANTHROPIC_API_KEY in the environment of that one command (never printed).
#   pyapi_page.sh errors | verify | estimate | gold | dry | init | plan --model M [--round K] | chain --model M | table | prereg
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$HERE"
export PYTHONDONTWRITEBYTECODE=1
step=$1; shift || true
PY=(nice -n 19 uv run --no-project --python 3.12 python)
SDK=(nice -n 19 uv run --no-project --python 3.12 --with anthropic==2.13.0 python)   # the steps that need the SDK: chain (calls) and dry (stub)
case "$step" in
  errors) "${PY[@]}" pyapi_page_errors.py ;;
  verify) "${PY[@]}" pyapi_page_verify.py ;;
  prereg) "${PY[@]}" pyapi_page_prereg.py ;;
  dry)    PYAPI_RUN_TIMEOUT=30 UV_OFFLINE=1 "${SDK[@]}" pyapi_page_run.py dry ;;
  chain)  "${SDK[@]}" pyapi_page_run.py chain "$@" ;;
  estimate|gold|init|plan|table) "${PY[@]}" pyapi_page_run.py "$step" "$@" ;;
  *) echo "unknown step $step" >&2; exit 2 ;;
esac
