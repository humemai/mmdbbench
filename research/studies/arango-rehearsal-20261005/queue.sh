#!/usr/bin/env bash
# queue.sh: the 1M rehearsal cells, one after another through cell.sh (cores 4-5, server 6g, client CLIENT_MEM, default 3g).
#   b1  3.12.11 (the campaign pin 563cb2c0), nLists forced to 12,643, fail-fast at the calibration target: expected to fire
#   b2  3.12.12, nLists 12,643, fail-fast on: expected to pass with recall near the other engines'
#   b3  3.12.11.1, nLists 12,643, fail-fast on: does the patch release carry the fix?
#   b4  3.12.12, the formula's default (round(4*sqrt(1,000,000)) = 4,000)
#   b5  3.12.11.1, the formula's default
#   b6  3.12.11 pin, nLists 12,643, fail-fast OFF: the lane as it stands, a positive control (recall 0.0 expected)
# Stops before starting a cell at or after STOP_AT (default 2026-10-05T03:00:00Z). Logs to out/queue.log.
H=$(dirname "$(readlink -f "$0")")
STOP_AT=${STOP_AT:-2026-10-05T03:00:00Z}
export CLIENT_MEM=${CLIENT_MEM:-3g}
P311=arangodb@sha256:563cb2c07af0aead37fd688b58f51d6eb534a3da6163621e130e67d7a55176c4
P3111=arangodb@sha256:f8e1590646f0600da50d4c8a03d0596e1a70453c24c145e54d80c792de247a43
P312=arangodb@sha256:4bc086d5050ca7ea11c6d00a36d8b910c838bb54ad553f8c1b715769d3499bcf
log() { echo "$(date -u +%FT%TZ) $*" >> "$H/out/queue.log"; }
run() {
  if [ "$(date -u +%s)" -ge "$(date -u -d "$STOP_AT" +%s)" ]; then log "STOP_AT reached, not starting $1"; exit 0; fi
  log "START $*"
  "$H/cell.sh" "$@" > /dev/null 2>&1
  log "END $1 rc=$? $(tail -1 "$H/out/cell-$1.txt" 2>/dev/null)"
}
log "queue start CLIENT_MEM=$CLIENT_MEM"
run b1-3.12.11-nl12643-gate "$P311" 12643 target
run b2-3.12.12-nl12643-gate "$P312" 12643 target
run b3-3.12.11.1-nl12643-gate "$P3111" 12643 target
run b4-3.12.12-default-gate "$P312" default target
run b5-3.12.11.1-default-gate "$P3111" default target
run b6-3.12.11-nl12643-nogate "$P311" 12643 off
log "queue DONE"
