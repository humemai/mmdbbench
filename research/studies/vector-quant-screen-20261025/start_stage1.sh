#!/usr/bin/env bash
# start_stage1.sh: runs stage 1 of the screen (README "Staged run": every arm on sift128 10k/100k and dbpedia-openai3-1536 100k) once the
# laptop timed queue has finished the two studies that decide what ships (native-columnar-ab, then native-commitsize-ab): the screen is
# post-paper exploration, and its heavy runs (quiet_build) would pause their timed rounds. Gives up after 72 h without the second marker.
# Launch: setsid nohup bash start_stage1.sh > start-stage1.out 2>&1 < /dev/null &   Ends with STAGE1-DONE rc=N in start-stage1.out.
# REMOVE WHEN: stage 1's results are scored into the README (then stage 2 takes the candidates to 1M).
A=$(cd "$(dirname "$0")" && pwd); Q=$A/../laptop-night-queue-20261022/state
end=$(( $(date +%s) + 72*3600 ))
for m in native-columnar-ab-laptop-20261025@ab.DONE native-commitsize-ab-laptop-20261025@ab.DONE; do
  until [ -e "$Q/$m" ]; do
    [ "$(date +%s)" -lt "$end" ] || { echo "$(date -Is) gave up waiting for $m"; exit 1; }
    sleep 300
  done
  echo "$(date -Is) $m present"
done
cd "$A" || exit 1
CELLS="sift128:10000:1000 sift128:100000:1000 dbpedia-openai3-1536:100000:1000" OUT="$A/out-stage1" \
  HEAVY_CPUS=4,5,8-15 NEED_GB=8 JOB_MEM_GB=10 bash ../../tools/quiet_build.sh bash "$A/run_screen.sh" full > "$A/stage1.out" 2>&1 < /dev/null
rc=$?
echo "$(date -Is) STAGE1-DONE rc=$rc"
