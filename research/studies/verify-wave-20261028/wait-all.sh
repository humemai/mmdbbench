#!/usr/bin/env bash
# wait-all.sh: poll every 5 min (deadline 3 h) until the 10 out/*.txt files have a '=== done' line; print what is missing at the end.
set -u
H=$(cd "$(dirname "$0")" && pwd); end=$((SECONDS + 10800))
want="10684-before-1993631cad 10655-before-1993631cad 10661-before-1993631cad 10658-before-1993631cad 10684-after-33e4747899 10655-after-33e4747899 10661-after-33e4747899 10658-after-33e4747899 10655-parent-ae5482570c 10661-parent-714a30ff1d"
while :; do
  miss=""; for w in $want; do grep -qs '^=== done' "$H/out/$w.txt" || miss="$miss $w"; done
  [ -z "$miss" ] && { echo "ALL DONE $(date -u +%FT%TZ)"; exit 0; }
  [ $SECONDS -ge $end ] && { echo "DEADLINE, missing:$miss"; exit 1; }
  sleep 300
done
