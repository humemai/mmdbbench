#!/usr/bin/env bash
# run.sh NAME MEM [PY_ARGS...]  -> one container heapprobe-NAME, cores 12-15, no swap, wheel env from the uv ephemeral env (uv run --no-project --with WHEEL).
# Several probe commands in one container: PROBE_CMD="cmd1 & cmd2 & wait" (uses $PY and probe path /h/probe.py).
set -u
H=$(cd "$(dirname "$0")" && pwd); ID=$1; NAME=heapprobe-$1; MEM=$2; shift 2
W=$(ls -t ~/build-scratch/wheel-main-*/arcadedb_embedded-*.whl | head -1)
SP=$(uv run --no-project --python 3.14 --with "$W" python -c "import arcadedb_embedded,os;print(os.path.dirname(os.path.dirname(arcadedb_embedded.__file__)))")
PYB=$(uv run --no-project --python 3.14 --with "$W" python -c "import sys,os;print(os.path.realpath(sys._base_executable))")
OV=$HOME/build-scratch/heapprobe-overlay  # merged-main python sources (git 7f65a6e642) over the wheel jars/jre; the wheel itself still has the old 4g default
PYR=$(dirname "$(dirname "$PYB")")
docker rm -f -v "$NAME" >/dev/null 2>&1
WORK=$(mktemp -d "$HOME/build-scratch/heapprobe-work-XXXX")  # disk-backed, NOT tmpfs: tmpfs data counts against the container limit (run 1 mistake)
mkdir -p "$H/log"
docker run --name "$NAME" --cpuset-cpus 12-15 -m "$MEM" --memory-swap "$MEM" \
  -v "$PYR:$PYR:ro" -v "$SP:$SP:ro" -v "$OV:$OV:ro" -v "$H:/h:ro" --user 1000:1000 -v "$WORK:/work" -e HOME=/tmp -e PYTHONPATH="$OV:$SP" -e PYTHONDONTWRITEBYTECODE=1 \
  python:3.12-slim bash -c "PY=$PYB; ${PROBE_CMD:-\$PY /h/probe.py $*}" > "$H/log/$ID.log" 2>&1
RC=$?
echo "container=$NAME exit=$RC oomkilled=$(docker inspect -f '{{.State.OOMKilled}}' "$NAME")" | tee -a "$H/log/$ID.log"
docker rm -f -v "$NAME" >/dev/null
rm -rf -- "$WORK"
