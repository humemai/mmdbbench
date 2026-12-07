#!/usr/bin/env bash
# start_after_g1.sh: starts chain.sh (NIK serial vs --gc=parallel, untimed, every heavy step through quiet_build.sh) once the G1 chain of ../graal-g1-20261024 has
# finished (its last line "G1-CHAIN-DONE" in ../graal-g1-20261024/out/chain.out; failed or not, the NIK probe runs after it so that two 16 GB builds never compete).
# quiet_build holds the quiet flag, so the timed queue pauses between rounds while a step runs; that is the accepted cost of this slot.
# Launch: setsid nohup bash start_after_g1.sh > out/start.out 2>&1 < /dev/null &   Gives up after 72 h without the marker.
# REMOVE WHEN: NIK-CHAIN-DONE is in out/chain.out (then this script has done its job).
A=$(cd "$(dirname "$0")" && pwd); G=$A/../graal-g1-20261024/out/chain.out
mkdir -p "$A/out"
end=$(( $(date +%s) + 72*3600 ))
until grep -q '^G1-CHAIN-DONE' "$G" 2>/dev/null; do
  [ "$(date +%s)" -lt "$end" ] || { echo "$(date -Is) gave up: no G1-CHAIN-DONE in $G after 72 h"; exit 1; }
  sleep 300
done
echo "$(date -Is) $(grep '^G1-CHAIN-DONE' "$G" | tail -1); starting chain.sh"
cd "$A" && exec bash chain.sh > out/chain.out 2>&1 < /dev/null
