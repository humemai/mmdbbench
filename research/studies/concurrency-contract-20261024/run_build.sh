#!/usr/bin/env bash
# run_build.sh BUILD ENVDIR OUTDIR name:script[:VAR=val,VAR=val] ...   Runs each probe in ENVDIR's uv project, stderr kept in the log.
# Stops nonzero after 3 probe runs without a RESULT line.
set -u
BUILD=$1; ENVDIR=$2; OUT=$3; shift 3
R=$(dirname "$(readlink -f "$0")"); mkdir -p "$OUT"; export BUILD
noresult=0
for spec in "$@"; do
  IFS=: read -r name script envs <<< "$spec"
  log="$OUT/$name.log"; echo "$(date +%T) start $name"
  ( cd "$ENVDIR" && env ${envs//,/ } uv run --frozen ${UV_PY:+--python $UV_PY} python -u "$R/$script" ) > "$log" 2>&1 < /dev/null
  rc=$?
  if grep -q '^RESULT ' "$log"; then echo "$(date +%T) $name rc=$rc result=yes"; else
    noresult=$((noresult + 1)); echo "$(date +%T) $name rc=$rc NO RESULT line ($noresult/3)"
    if [ "$noresult" -ge 3 ]; then echo "3 runs without a result line: stop"; exit 2; fi
  fi
done
echo "DONE $BUILD noresult=$noresult"
