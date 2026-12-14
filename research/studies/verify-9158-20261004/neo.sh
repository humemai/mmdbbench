#!/usr/bin/env bash
# neo.sh: start Neo4j 2026.08.1 (image e702d6b535d9, the hunt's reference) on cores 12-15 with -m 3g, run neo_extras.py,
# stop and remove it (no volume: the database lives in the container layer and goes with it). Output: out/neo4j-extras.txt.
set -u
V=$(cd "$(dirname "$0")" && pwd)
PW=$(cat "$V/../hunt-cypher-20261003/.neo4j-pass")
"$V/memgate.sh" 3 || exit 3
NAME=v9158-neo4j
docker rm -f -v $NAME >/dev/null 2>&1
docker run -d --name $NAME --cpuset-cpus 12-15 -m 3g --memory-swap 3g -p 127.0.0.1:17689:7687 \
  -e NEO4J_AUTH="neo4j/$PW" -e NEO4J_server_memory_heap_max__size=1g -e NEO4J_server_memory_heap_initial__size=1g \
  -e NEO4J_server_memory_pagecache_size=256m e702d6b535d9 > /dev/null || exit 1
trap 'docker rm -f -v $NAME >/dev/null 2>&1' EXIT
for i in $(seq 1 90); do docker logs $NAME 2>&1 | grep -q "Started." && break; sleep 2; done
docker logs $NAME 2>&1 | grep -E "Started|version" | head -3
cd "$V" && taskset -c 12-15 uv run -q --no-project --no-config --with neo4j==6.2.0 python neo_extras.py > "$V/out/neo4j-extras.txt" 2>&1
echo "neo_extras rc=$?"
