#!/usr/bin/env bash
# run_probe.sh LABEL WITH_SPEC N [example args...]: N runs of ex21_probe.py on the engine in WITH_SPEC (a wheel path or a pip spec); logs in logs/LABEL_runK.log
set -u; D=$(cd "$(dirname "$0")" && pwd); L=$1; W=$2; N=$3; shift 3
for k in $(seq 1 "$N"); do
  S=$HOME/build-scratch/gav-restore-dbs/$L-$k; rm -rf "$S"; mkdir -p "$S"
  ( cd "$S" && uv run --no-project --python 3.12 --with "$W" python -I "$D/ex21_probe.py" --db-path "$S/db" "$@" ) > "$D/logs/${L}_run$k.log" 2>&1
  echo "rc=$? $(grep -h 'PROBE restored\|PROBE RESULT' "$D/logs/${L}_run$k.log" | tr '\n' ' ')" >> "$D/logs/${L}.summary"
  rm -rf "$S"
done
echo DONE >> "$D/logs/${L}.summary"
