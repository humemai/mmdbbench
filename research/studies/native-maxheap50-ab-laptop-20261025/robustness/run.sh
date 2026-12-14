#!/usr/bin/env bash
# REMOVE WHEN: the native-maxheap50-ab-laptop study (README in this folder) is finished.
# run.sh ID MEM ARM [PY_ARGS...]  -> one container nheapprobe-ID, cores 8-13, -m MEM, no swap, the pinned native dev1 wheel (unzipped dir mounted read-only), python:3.12-slim.
#   ARM = d80 (no isolate args: GraalVM default) | h50 (-XX:MaximumHeapSizePercent=50). Several probe commands in one container: PROBE_CMD="cmd1 & cmd2 & wait" ($PY, /h/probe_native.py; $ISO in the commands is the arm's args).
set -u
H=$(cd "$(dirname "$0")" && pwd); S=$(dirname "$H"); ID=$1; MEM=$2; ARM=$3; shift 3; NAME=nheapprobe-$ID
. "$S/env.sh"
case $ARM in d80) ISO="";; h50) ISO="-XX:MaximumHeapSizePercent=50";; *) echo "bad arm $ARM"; exit 1;; esac
[ "$(sha256sum "$WHEEL" | cut -d' ' -f1)" = "$WANT_SHA" ] || { echo "wheel hash differs: stop"; exit 1; }
[ -d "$NAT/arcadedb_native" ] || { mkdir -p "$NAT"; unzip -q -o "$WHEEL" -d "$NAT" || exit 1; }
docker rm -f -v "$NAME" >/dev/null 2>&1
WORK=$(mktemp -d "$HOME/build-scratch/nheapprobe-work-XXXX")  # disk-backed, NOT tmpfs: tmpfs data counts against the container limit (the JVM study's run 1 mistake)
mkdir -p "$H/log"; L=$H/log/$ARM.$ID.log
docker run --name "$NAME" --cpuset-cpus 8-13 -m "$MEM" --memory-swap "$MEM" \
  -v "$NAT:/nat:ro" -v "$H:/h:ro" --user 1000:1000 -w /work -v "$WORK:/work" -e HOME=/tmp -e PYTHONPATH=/nat -e PYTHONDONTWRITEBYTECODE=1 \
  -e ARCADEDB_NATIVE_ISOLATE_ARGS="$ISO" -e ISO="$ISO" \
  python:3.12-slim bash -c "PY=python3; ${PROBE_CMD:-\$PY /h/probe_native.py $*}" > "$L" 2>&1
RC=$?
echo "container=$NAME arm=$ARM mem=$MEM exit=$RC oomkilled=$(docker inspect -f '{{.State.OOMKilled}}' "$NAME")" | tee -a "$L"
docker rm -f -v "$NAME" >/dev/null
rm -rf -- "$WORK"
