# master_env.sh: sourced by run_matrix.sh and pipeline_master.sh. Needs $M (the JPype master clone).
# resolve_master 3.14t|3.14 -> "env PYTHONPATH=<uv archive site-packages with the built wheel> <uv's interpreter>": one `uv run` (builds/caches the wheel), then plain interpreter runs (a `uv run --with` per run rebuilt the wheel every time, 3 s each)
resolve_master() {
  local v=$1 py pp
  py=$(uv python find "$v") || return 1
  pp=$(uv run --no-project --python "$v" --with "$M" python -c "import sys,os; print(os.pathsep.join(p for p in sys.path if 'archive-v0' in p))") || return 1
  [ -n "$pp" ] || return 1
  echo "env PYTHONPATH=$pp $py"
}
