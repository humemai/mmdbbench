#!/usr/bin/env bash
# Untimed laptop sweep, through quiet_build (cores 12-15, never the timed pair 6,7).
set -u
D=$(cd "$(dirname "$0")" && pwd); rm -f "$D/arcade-sweep.jsonl"
for spec in "e2 1" "e2 2" "e2_500k 1"; do
  set -- $spec
  HEAVY_CPUS=12-15 NEED_GB=6 JOB_MEM_GB=7 $REPOS/humemai/arcadedb-embedded-python/.notes/bench/tools/quiet_build.sh \
    uv run --no-project --python 3.13 --with numpy --with arcadedb-embedded==26.10.2.post1 python "$D/sweep_arcade.py" "$1" "$2" "$D/arcade-sweep.jsonl" 2>&1 | tee -a "$D/arcade-sweep.log"
done
echo SWEEP-DONE >> "$D/arcade-sweep.log"
