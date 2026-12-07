#!/usr/bin/env bash
# start_after_nik.sh: re-runs the G1 chain after the 2026-10-25 smoke failure, once the NIK parallel-GC chain has finished.
# chain.sh -> build.sh (through quiet_build) skips every finished toolchain step (stamps in $W/out) and runs only the smoke, now with the full
# builder output in $W/logs/smoke-{serial,g1}-build.log; if the smoke passes, chain.sh goes on to probe.sh.
# Waits for the last line of ../nik-parallel-gc-20261025/out/chain.out to start with NIK-CHAIN-DONE (NIK's chain.sh truncates that file when it
# starts, so launch this AFTER the NIK chain, or a stale NIK-CHAIN-DONE line lets it fire at once; quiet_build still serialises the heavy slot).
# Launch: setsid nohup bash start_after_nik.sh > out/start-nik.out 2>&1 < /dev/null &      Gives up after 24 h.
# REMOVE WHEN: G1-CHAIN-DONE is in out/chain.out again (this script has then done its job).
A=$(cd "$(dirname "$0")" && pwd); N=$A/../nik-parallel-gc-20261025/out/chain.out; W=${G1_WORK:-$HOME/build-scratch/graal-g1/work}
mkdir -p "$A/out" "$W/logs"
end=$(( $(date +%s) + 24*3600 ))
until tail -1 "$N" 2>/dev/null | grep -q '^NIK-CHAIN-DONE'; do
  [ "$(date +%s)" -lt "$end" ] || { echo "$(date -Is) gave up: no NIK-CHAIN-DONE after 24 h"; exit 1; }
  sleep 120
done
echo "$(date -Is) $(tail -1 "$N"); starting chain.sh (smoke re-run, then probe)"
[ -e "$W/logs/build.out.smoke-failed-20261025" ] || cp "$W/logs/build.out" "$W/logs/build.out.smoke-failed-20261025" 2>/dev/null
cd "$A" && exec bash chain.sh > out/chain.out 2>&1 < /dev/null
