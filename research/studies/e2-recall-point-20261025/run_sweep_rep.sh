#!/usr/bin/env bash
# Replicate of the e2_500k rows near the decision (second independent build), untimed, through quiet_build on cores 12-15.
set -u
D=$(cd "$(dirname "$0")" && pwd)
SWEEP_EFS=800,1200,1600 HEAVY_CPUS=12-15 NEED_GB=6 JOB_MEM_GB=7 $REPOS/humemai/arcadedb-embedded-python/.notes/bench/tools/quiet_build.sh \
  uv run --no-project --python 3.13 --with numpy --with arcadedb-embedded==26.10.2.post1 python "$D/sweep_arcade.py" e2_500k 2 "$D/arcade-sweep.jsonl" >> "$D/arcade-sweep.log" 2>&1
echo SWEEP-REP-DONE >> "$D/arcade-sweep.log"
