#!/usr/bin/env bash
# Run memcmp.py once per engine, each in its own process at nice 19, databases under a scratch directory on disk (not /tmp, which is RAM). One JSON line per engine
# goes to the output file; the scratch directory is removed at the end (only what this script created).
set -u
S=/tmp/claude-1000/-home-tk-repos-humemai/abf075fb-1ac0-4818-b275-508b780acf16/scratchpad
OUT="$S/memcmp.out"
W=$(mktemp -d "$HOME/build-scratch/memcmp.XXXXXX") || exit 2
: > "$OUT"
run() { # label, then: [--with PKG ...] -- [NAME=value ...]
  local label=$1; shift
  local withs=() envs=() d
  while [ $# -gt 0 ] && [ "$1" != "--" ]; do withs+=("$1"); shift; done
  [ $# -gt 0 ] && shift
  envs=("$@")
  d="$W/$label"; mkdir -p "$d"
  env ${envs[@]+"${envs[@]}"} nice -n 19 uv run --no-project --python 3.12 ${withs[@]+"${withs[@]}"} python -I "$S/memcmp.py" "$label" "$d" >> "$OUT" 2> "$W/$label.err" || echo "FAILED $label: $(tail -n 3 "$W/$label.err")" >> "$OUT"
}
run python --
run sqlite --
run duckdb --with duckdb --
run arcadedb-default --with arcadedb==26.11.1.post2 --
run arcadedb-log-tuned --with arcadedb==26.11.1.post2 -- "ARCADEDB_NATIVE_ISOLATE_ARGS=-Xmx64m -Darcadedb.maxPageRAM=8"
echo "done" >> "$OUT"
rm -rf -- "$W"
