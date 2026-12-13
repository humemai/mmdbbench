#!/usr/bin/env bash
# One slot of the untimed neighbour: the harness `load` step of one backend, over and over, until the scope is stopped. Usage: nb_loop.sh BACKEND WORKDIR CPUS LOG
# Needs KV_CLI, KV_DATA, KV_MEM_GB, DUCKDB_PIN and WORKDIR/params.json. A line per load in LOG: "<backend> <t0> <t1> <rc>"; a load that says "skipped" counts as rc 99.
set -u
B=$1; W=$2; CPUS=$3; LOG=$4
cli() { uv run --no-project --with "duckdb==$DUCKDB_PIN" python -I "$KV_CLI" "$@"; }
while :; do
  rm -rf "$W/store"
  t0=$(date +%s.%N)
  out=$(cli load --data-root "$KV_DATA" --work "$W" --cpus "$CPUS" --mem-gb "$KV_MEM_GB" --clients 2 --backend "$B" 2>&1); rc=$?
  case "$out" in *skipped*) rc=99 ;; esac
  [ "$rc" -eq 0 ] || printf '%s\n' "$out" | tail -3 >> "$LOG.err"
  echo "$B $t0 $(date +%s.%N) $rc" >> "$LOG"
done
