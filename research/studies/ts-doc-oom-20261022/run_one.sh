#!/usr/bin/env bash
# run_one.sh TAG IMAGE CAP HEAP LIMIT [overlay-dir] [extra probe args...]: one probe run in a container capped at CAP (swap off), -Xmx HEAP.
# Called inside tools/quiet_build.sh (declared 7 GB for a 6g container). Removes its container on exit.
set -u; D=$(cd "$(dirname "$0")" && pwd); TAG=$1 IMG=$2 CAP=$3 HEAP=$4 LIMIT=$5; OV=${6:-}; shift 6 2>/dev/null || shift $#
LP=${LP:-~/bench-data/tsbs/cpu_influx_s1000.lp}; NAME=tsdoc-$TAG-$$
trap 'docker rm -f -v $NAME >/dev/null 2>&1' EXIT
ENVV=(); VOL=(); [ -n "$OV" ] && { VOL=(-v "$OV:/ov:ro"); ENVV=(-e PYTHONPATH=/ov); }
docker run --rm --name "$NAME" -m "$CAP" --memory-swap "$CAP" "${VOL[@]}" "${ENVV[@]}" \
  -v "$D:/work" -v "$(dirname "$LP"):/data:ro" --entrypoint python "$IMG" /work/probe.py \
  --lp "/data/$(basename "$LP")" --limit "$LIMIT" --heap "$HEAP" --out "/work/logs/$TAG.jsonl" --cache "/work/cache/corpus-$LIMIT.pkl" "$@" \
  > "$D/logs/$TAG.stdout" 2>&1
echo "$TAG rc=$? $(docker inspect -f '{{.State.OOMKilled}}' $NAME 2>/dev/null)" >> "$D/logs/rc.txt"
