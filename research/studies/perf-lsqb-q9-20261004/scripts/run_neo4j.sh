#!/usr/bin/env bash
# run_neo4j.sh PERSONS MSGS ROUNDS OUTNAME: the harness's pinned Neo4j image (runner.py, 2026.08.1-community) as a
# server on cores 6-7 (-m 3g --memory-swap 3g, heap 1g, page cache 1g) and the harness client (dbbench:client,
# -m 1g) on the same cores, one after the other in the hunt's queue, never beside another measured container. The two
# caps total 4g, so the memory guard is the hunt's (MemAvailable - 4 GiB >= 8 GiB). Same telemetry as run.sh.
set -euo pipefail
P=$1; M=$2; R=$3; NAME=$4
N=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/perf-lsqb-q9-20261004
W=$HOME/hunt-work/lsqb-20261004
IMG=neo4j@sha256:e702d6b535d9d3ae01ee7b132ec87aa40e23d3f0ace82fbfc344e2048cb81960
[ -d "$W/exp" ] || { echo "no harness archive at $W/exp (run_yard.sh makes it)"; exit 2; }
while :; do
  ma=$(awk '/MemAvailable/ {print $2}' /proc/meminfo)
  if [ $(( ma - 4*1024*1024 )) -ge $(( 8*1024*1024 )) ]; then break; fi
  echo "memguard wait MemAvailable_kB=$ma $(date -u +%FT%TZ)" >&2; sleep 60
done
docker network inspect lsqbnet >/dev/null 2>&1 || docker network create lsqbnet >/dev/null
DBD=$W/db/$NAME; rm -rf "$DBD"; mkdir -p "$DBD/data" "$DBD/logs" "$DBD/tmp"
SRV=lsqbneo
docker rm -f -v $SRV >/dev/null 2>&1 || true
docker run -d --name $SRV --network lsqbnet --user "$(id -u):$(id -g)" --cpuset-cpus 6-7 -m 3g --memory-swap 3g \
  -e NEO4J_AUTH=neo4j/dbbenchpass -e NEO4J_server_memory_heap_initial__size=1g -e NEO4J_server_memory_heap_max__size=1g \
  -e NEO4J_server_memory_pagecache_size=1g -e NEO4J_db_checkpoint_interval_time=5s \
  -v "$DBD/data:/data" -v "$DBD/logs:/logs" $IMG >/dev/null
end=$(( $(date +%s) + 180 ))
until docker logs $SRV 2>&1 | grep -q "Started\." || [ "$(date +%s)" -ge $end ]; do sleep 2; done
docker logs $SRV 2>&1 | grep -q "Started\." || { echo "neo4j did not start"; docker logs $SRV 2>&1 | tail -20; docker rm -f -v $SRV; exit 1; }
python3 "$N/scripts/hw.py" snap > "$W/hw-$NAME.before"; rm -f "$W/hw-$NAME.samples"
python3 "$N/scripts/hw.py" sample "$W/hw-$NAME.samples" 2 "lsqbneocl-$$" & SAMP=$!
set +e
docker run --rm --name "lsqbneocl-$$" --network lsqbnet --user "$(id -u):$(id -g)" --cpuset-cpus 6-7 -m 1g --memory-swap 1g \
  -e HOME=/tmp -e PYTHONUNBUFFERED=1 -e BENCH_SERVER_HOST=$SRV -e BENCH_GRAPH_PERSON_LIMIT=$P -e BENCH_GRAPH_MSG_LIMIT=$M \
  -v "$W/exp/benchmarks/experiments:/work:ro" -v "$HOME/bench-data:/data:ro" -v "$DBD/tmp:/tmp" -v "$N/scripts:/scripts:ro" -w /tmp \
  dbbench:client python /scripts/yard_neo4j.py "$R" > "$N/out/$NAME.txt" 2> "$W/err-$NAME.log"
RC=$?
set -e
kill $SAMP 2>/dev/null || true; wait $SAMP 2>/dev/null || true
python3 "$N/scripts/hw.py" snap > "$W/hw-$NAME.after"
python3 "$N/scripts/hw.py" diff "$W/hw-$NAME.before" "$W/hw-$NAME.after" "$W/hw-$NAME.samples" > "$N/out/$NAME.hw.json"
echo "rc=$RC harness $(cat $W/exp/HEAD) server $IMG" >> "$N/out/$NAME.txt"
docker rm -f -v $SRV >/dev/null
tail -5 "$W/err-$NAME.log" | sed 's/^/  [stderr] /'
grep -E "^(RESULT|SUMMARY|rc=)" "$N/out/$NAME.txt"; cat "$N/out/$NAME.hw.json"; echo
docker run --rm -v "$W/db:/d" alpine rm -rf "/d/$NAME" 2>/dev/null || rm -rf "$DBD"
