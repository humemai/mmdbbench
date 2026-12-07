#!/usr/bin/env bash
# run_yard.sh PERSONS MSGS ROUNDS OUTNAME: LadybugDB yardstick (yard_ladybug.py) in dbbench:client on cores 6-7,
# -m 4g --memory-swap 4g, behind the memory guard, with the same telemetry as run.sh. The harness is a read-only
# git archive of HEAD (benchmarks/experiments), the corpus read-only, the database under ~/hunt-work.
set -euo pipefail
P=$1; M=$2; R=$3; NAME=$4
N=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/perf-lsqb-q9-20261004
W=$HOME/hunt-work/lsqb-20261004
REPO=$REPOS/humemai/arcadedb-embedded-python
if [ ! -d "$W/exp" ]; then mkdir -p "$W/exp"; git -C "$REPO" archive HEAD benchmarks/experiments | tar -x -C "$W/exp"; git -C "$REPO" rev-parse HEAD > "$W/exp/HEAD"; fi
while :; do
  ma=$(awk '/MemAvailable/ {print $2}' /proc/meminfo)
  if [ $(( ma - 4*1024*1024 )) -ge $(( 8*1024*1024 )) ]; then break; fi
  echo "memguard wait MemAvailable_kB=$ma $(date -u +%FT%TZ)" >&2; sleep 60
done
DBD=$W/db/$NAME; rm -rf "$DBD"; mkdir -p "$DBD"
python3 "$N/scripts/hw.py" snap > "$W/hw-$NAME.before"; rm -f "$W/hw-$NAME.samples"
python3 "$N/scripts/hw.py" sample "$W/hw-$NAME.samples" 2 "lsqbyard-$$" & SAMP=$!
set +e
docker run --rm --name "lsqbyard-$$" --user "$(id -u):$(id -g)" --cpuset-cpus 6-7 -m 4g --memory-swap 4g -e HOME=/tmp \
  -e PYTHONUNBUFFERED=1 -e BENCH_GRAPH_PERSON_LIMIT=$P -e BENCH_GRAPH_MSG_LIMIT=$M \
  -v "$W/exp/benchmarks/experiments:/work:ro" -v "$HOME/bench-data:/data:ro" -v "$DBD:/tmp" -v "$N/scripts:/scripts:ro" -w /tmp \
  dbbench:client python /scripts/yard_ladybug.py "$R" > "$N/out/$NAME.txt" 2> "$W/err-$NAME.log"
RC=$?
set -e
kill $SAMP 2>/dev/null || true; wait $SAMP 2>/dev/null || true
python3 "$N/scripts/hw.py" snap > "$W/hw-$NAME.after"
python3 "$N/scripts/hw.py" diff "$W/hw-$NAME.before" "$W/hw-$NAME.after" "$W/hw-$NAME.samples" > "$N/out/$NAME.hw.json"
echo "rc=$RC harness $(cat $W/exp/HEAD) image $(docker image inspect -f '{{.Id}}' dbbench:client | cut -c1-19)" >> "$N/out/$NAME.txt"
tail -5 "$W/err-$NAME.log" | sed 's/^/  [stderr] /'
grep -E "^(RESULT|SUMMARY|rc=)" "$N/out/$NAME.txt"; cat "$N/out/$NAME.hw.json"; echo
rm -rf "$DBD"
