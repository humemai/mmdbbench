#!/usr/bin/env bash
# usage: retry2.sh LOG ENVASSIGNMENTS... -- smoke2 args
log=$1; shift
envs=(); while [ "$1" != "--" ]; do envs+=("$1"); shift; done; shift
for i in $(seq 1 400); do
  env "${envs[@]}" NEED_GB=${NEED_GB:-2} $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/build-scratch-scripts/redis-docs/smoke2.sh "$@" > "$log" 2>&1
  if grep -q 'another runner already holds' "$log"; then sleep 20; continue; fi
  break
done
echo EXIT >> "$log"
