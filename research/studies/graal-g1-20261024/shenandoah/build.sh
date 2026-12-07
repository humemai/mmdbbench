#!/usr/bin/env bash
# Host driver (Shenandoah arm of oracle/graal#12237): builds the toolchain image (the Dockerfile of the G1 study, same digest) and runs build_inner.sh in a
# container with the same limits as ../build.sh (-m 16g, cores 4,5,8-15, never 6,7). Does NOT call quiet_build itself: tools/measure_queue.sh wraps the
# MEASURE-QUEUE line in quiet_build (see README.md for the proposed lines). Manual launch, detached:
#   NEED_GB=16 JOB_MEM_GB=17 setsid nohup bash .../tools/quiet_build.sh bash .../graal-g1-20261024/shenandoah/build.sh > $W/logs/build.out 2>&1 < /dev/null &
# Last line: "SHEN-BUILD-DONE rc=N step=..."
set -u; A=$(cd "$(dirname "$0")" && pwd); P=$(cd "$A/.." && pwd); W=${SHEN_WORK:-$HOME/build-scratch/graal-shen/work}; IMG=graal-shen-build:20261026; NAME=graal-shen-build-$$
mkdir -p "$W/home" "$W/out" "$W/logs"
# Same command and context (the G1 study folder) as ../build.sh, so the same Dockerfile bytes (ubuntu 24.04 by digest) and the same cached layers: the same toolchain image under a new tag.
docker build -q -t "$IMG" "$P" || { echo "SHEN-BUILD-DONE rc=1 step=docker-build"; exit 1; }
docker run --rm --name "$NAME" -m 16g --memory-swap 16g --cpuset-cpus 4,5,8-15 --user "$(id -u):$(id -g)" \
  -e HOME=/work/home -e W=/work -e SHEN_ALLOW_MOVED="${SHEN_ALLOW_MOVED:-0}" -v "$W":/work -v "$A":/scripts:ro -v "$P":/g1study:ro "$IMG" bash /scripts/build_inner.sh
rc=$?
echo "SHEN-BUILD-DONE rc=$rc step=$(cat "$W/out/last_step" 2>/dev/null)"; exit $rc
