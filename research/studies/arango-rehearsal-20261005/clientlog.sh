#!/usr/bin/env bash
# clientlog.sh: started 2026-10-04 ~18:17Z, after cell b1, beside the running queue.sh (which must not be edited): follows
# every client container of the rehearsal (name cli-l3d_arangodb_dense_*) with `docker logs -f` into
# out/client-<UTC start>-<id12>.log, so a cell that fails keeps its PHASE timings and FAILFAST-GATE line (the runner keeps
# only the stderr tail of a failed cell). Exits at "queue DONE" in out/queue.log or after 6 h.
H=$(dirname "$(readlink -f "$0")"); end=$(( $(date +%s) + 21600 )); seen=" "
while [ $(date +%s) -lt $end ] && ! grep -q "queue DONE" "$H/out/queue.log"; do
  for id in $(docker ps -q --filter name=cli-l3d_arangodb_dense); do
    case "$seen" in *" $id "*) continue ;; esac
    seen="$seen$id "
    st=$(docker inspect -f '{{.State.StartedAt}}' "$id" | cut -c1-19 | tr -d ':-')
    docker logs -f "$id" > "$H/out/client-${st}Z-$id.log" 2>&1 &
  done
  sleep 3
done
