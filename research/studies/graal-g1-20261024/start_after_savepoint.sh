#!/usr/bin/env bash
# start_after_savepoint.sh: starts chain.sh (G1 vs Serial, untimed, every heavy step through quiet_build.sh) once the laptop timed queue has finished
# native-compat, the savepoint replicate and the native 50% heap study (2026-10-25: the heap study decides a shipping default, G1 is exploratory).
# quiet_build holds the quiet flag, so the timed queue pauses between rounds while a G1 step runs; that is the accepted cost of this slot.
# Launch: setsid nohup bash start_after_savepoint.sh > out/start.out 2>&1 < /dev/null &   Gives up after 48 h without the marker.
# REMOVE WHEN: G1-CHAIN-DONE is in out/chain.out (then this script has done its job).
A=$(cd "$(dirname "$0")" && pwd); Q=$A/../laptop-night-queue-20261022/state
mkdir -p "$A/out"
end=$(( $(date +%s) + 48*3600 ))
until [ -e "$Q/native-maxheap50-ab-laptop-20261025@ab.DONE" ]; do
  [ "$(date +%s)" -lt "$end" ] || { echo "$(date -Is) gave up: no native-maxheap50@ab DONE after 48 h"; exit 1; }
  sleep 300
done
echo "$(date -Is) native-maxheap50@ab DONE ($(cat "$Q/native-maxheap50-ab-laptop-20261025@ab.DONE")); starting chain.sh"
cd "$A" && exec bash chain.sh > out/chain.out 2>&1 < /dev/null
