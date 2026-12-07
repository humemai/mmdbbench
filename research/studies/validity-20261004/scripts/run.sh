#!/usr/bin/env bash
# run.sh ARM(pin|new) SCRIPT OUTNAME [ENV=VAL ...]
# One ArcadeDB bindings container on cores 6-7, 3g cap (coordinator rule), -Xmx2g via ARCADEDB_HEAP,
# DB under ~/hunt-work (real disk), harness = git archive HEAD copy, outputs to the notes out/ dir.
set -euo pipefail
ARM=$1; SCRIPT=$2; OUTNAME=$3; shift 3
N=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/validity-20261004
W=$HOME/hunt-work/validity-20261004
IMG=refresh-arcadedb:$ARM
"$N/scripts/memguard.sh"
echo "power $(powerprofilesctl get) load $(cut -d' ' -f1-3 /proc/loadavg) $(date -u +%FT%TZ) arm=$ARM image=$(docker image inspect -f '{{.Id}}' $IMG | cut -c1-19)"
SLEEPCK='import time; print(round(time.clock_gettime(time.CLOCK_BOOTTIME) - time.monotonic(), 3))'
S0=$(python3 -c "$SLEEPCK")
DBD=$W/db/$ARM-$OUTNAME; rm -rf "$DBD"; mkdir -p "$DBD"
ENVS=(-e HOME=/tmp -e ARCADEDB_HEAP=2g -e PYTHONPATH=/work -e PYTHONUNBUFFERED=1)
for kv in "$@"; do ENVS+=(-e "$kv"); done
docker run --rm --name "validity-$ARM-$OUTNAME" --label validity-hunt=1 \
  --cpuset-cpus 6-7 -m 3g --memory-swap 3g --user "$(id -u):$(id -g)" \
  "${ENVS[@]}" \
  -v "$W/exp/benchmarks/experiments:/work:ro" -v "$HOME/bench-data:/data:ro" \
  -v "$DBD:/tmp" -v "$N/scripts:/scripts:ro" -v "$N/out:/out" \
  -w /tmp "$IMG" python "/scripts/$SCRIPT" "/out/${OUTNAME}_$ARM.json" 2>&1 | tee "$N/out/${OUTNAME}_$ARM.log"
S1=$(python3 -c "$SLEEPCK")
echo "sleepcheck boottime_minus_monotonic before=$S0 after=$S1 $( [ "$S0" = "$S1" ] && echo no-sleep || echo SLEPT-rerun )" | tee -a "$N/out/${OUTNAME}_$ARM.log"
