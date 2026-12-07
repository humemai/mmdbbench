#!/usr/bin/env bash
# Host driver: builds the toolchain image and runs build_inner.sh in a container (own -m 16g, cores 4,5,8-15, never 6,7).
# Launch (detached, through the heavy-job wrapper):
#   NEED_GB=16 JOB_MEM_GB=17 setsid nohup bash .../tools/quiet_build.sh bash .../graal-g1-20261024/build.sh > $W/logs/build.out 2>&1 < /dev/null &
# Last line: "G1-BUILD-DONE rc=N step=..."
set -u; A=$(cd "$(dirname "$0")" && pwd); W=${G1_WORK:-$HOME/build-scratch/graal-g1/work}; IMG=graal-g1-build:20261024; NAME=graal-g1-build-$$
mkdir -p "$W/home" "$W/out" "$W/logs"
docker build -q -t "$IMG" "$A" || { echo "G1-BUILD-DONE rc=1 step=docker-build"; exit 1; }
docker run --rm --name "$NAME" -m 16g --memory-swap 16g --cpuset-cpus 4,5,8-15 --user "$(id -u):$(id -g)" \
  -e HOME=/work/home -e W=/work -v "$W":/work -v "$A":/scripts:ro "$IMG" bash /scripts/build_inner.sh
rc=$?
echo "G1-BUILD-DONE rc=$rc step=$(cat "$W/out/last_step" 2>/dev/null)"; exit $rc
