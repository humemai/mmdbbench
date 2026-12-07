#!/bin/sh
# REMOVE WHEN: the served-cold issue is filed and closed. My re-run of the agent's driver: q (first request is the SQL query) and w (select 1 first), both images, 3 interleaved fresh starts, cores 12-15.
S=/tmp/claude-1000/-home-tk-repos-humemai/444f03a5-2936-4d8a-af44-33d62a815481/scratchpad
D=$(cd "$(dirname "$0")/.." && pwd); O=$D/me/runs
REL=arcadedata/arcadedb:26.10.2; SNAP=arcadedb-snap:sweep-a759246daa-ci
for i in 1 2 3; do for mode in q w; do
  python3 $D/driver.py run $REL me-rel-$mode $mode $S/data-rel $O 1 ""
  python3 $D/driver.py run $SNAP me-snap-$mode $mode $S/data-snap $O 1 ""
done; done
echo VERIFY-DONE
